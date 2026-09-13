# -*- coding: utf-8 -*-
'''K-means (алгоритм Ллойда) на чистом numpy — замена scikit-learn.KMeans.

scikit-learn использовался в боте ровно один раз — для поиска доминантных
цветов аватарки — и тянул за собой scipy/joblib/threadpoolctl (~200 МБ и
~1 секунду на импорт). Собственная реализация сохраняет смысл параметров
scikit-learn (random_state, max_iter, tol, n_init) и даёт сопоставимую
инерцию, но работает заметно быстрее:

- float32: для 8-битных RGB-каналов точности достаточно, а матричные
  операции выполняются вдвое быстрее, чем в float64;
- шаг присвоения считается через разложение
  ||x - c||² = ||x||² - 2·(x·c) + ||c||², то есть сводится к одному вызову
  BLAS (X @ C.T) вместо цикла по центрам;
- поддерживаются веса точек: одинаковые цвета учитываются одним элементом
  с весом-частотой, поэтому аватарки с плоским артом (мало уникальных
  цветов) кластеризуются в десятки раз быстрее;
- пустые кластеры переинициализируются самой дальней точкой;
- результат детерминирован при фиксированном random_state.'''

import numpy as np

__all__ = ['kMeans']


def _kMeansPlusPlus(X: np.ndarray, k: int, rng: np.random.Generator,
                    weights: np.ndarray) -> np.ndarray:
    '''Инициализация k-means++: центры выбираются последовательно, каждый
    следующий — с вероятностью, пропорциональной взвешенному квадрату
    расстояния до ближайшего уже выбранного центра.'''
    n = X.shape[0]
    centers = np.empty((k, X.shape[1]), dtype=X.dtype)
    centers[0] = X[int(rng.integers(0, n))]
    closest = ((X - centers[0]) ** 2).sum(axis=1, dtype=np.float64)
    closest *= weights
    for i in range(1, k):
        total = float(closest.sum())
        if total <= 0.0:
            # все точки совпадают с выбранными центрами — добираем случайно
            centers[i:] = X[rng.integers(0, n, size=k - i)]
            break
        centers[i] = X[int(rng.choice(n, p=closest / total))]
        d = ((X - centers[i]) ** 2).sum(axis=1, dtype=np.float64)
        d *= weights
        np.minimum(closest, d, out=closest)
    return centers


def kMeans(points: np.ndarray, k: int, *, weights: np.ndarray | None = None,
           random_state: int = 42, max_iter: int = 100, tol: float = 1e-4,
           n_init: int = 1) -> tuple[np.ndarray, float]:
    '''Кластеризация методом k-средних с взвешенными точками.

    points: (N, D) — признаки; weights: (N,) — веса точек (None = все по 1);
    возвращает (центры (k, D) float32, взвешенная инерция).

    Смысл параметров совпадает со scikit-learn.KMeans: random_state задаёт
    детерминированность, max_iter — предел итераций Ллойда, tol — порог
    сдвига центров (масштируется дисперсией данных), n_init — число
    перезапусков с разными инициализациями (берётся лучший по инерции).'''
    if points.ndim != 2:
        raise ValueError('points должен быть двумерным массивом (N, D)')
    if len(points) == 0:
        raise ValueError('пустой набор точек')
    rng = np.random.default_rng(random_state)
    X = np.ascontiguousarray(points, dtype=np.float32)
    n, dim = X.shape
    ww = np.ones(n, dtype=np.float64) if weights is None else np.asarray(weights, dtype=np.float64)
    # взвешенные точки (x·w) считаются один раз, а не на каждой итерации
    Xw = np.ascontiguousarray(X * ww[:, None].astype(np.float32), dtype=np.float32)
    X2 = np.einsum('ij,ij->i', X, X)  # ||x||²; float32 точно для целых 0..255
    # порог сходимости, как в scikit-learn: доля средней дисперсии данных
    threshold = max(tol * float(np.mean(X.astype(np.float64).var(axis=0))), 1e-12)

    best_centers: np.ndarray | None = None
    best_inertia = float('inf')
    d = np.empty((n, k), dtype=np.float32)  # буфер расстояний (переиспользуется)
    for _ in range(max(1, n_init)):
        centers = _kMeansPlusPlus(X, k, rng, ww)
        prev_labels: np.ndarray | None = None
        for _iteration in range(max_iter):
            # расстояния от всех точек до всех центров одним BLAS-вызовом:
            # ||x - c||² = ||x||² - 2·(x·c) + ||c||²
            np.matmul(X, centers.T, out=d)
            d *= -2
            d += X2[:, None]
            d += np.einsum('ij,ij->i', centers, centers)
            labels = np.argmin(d, axis=1)
            if prev_labels is not None and np.array_equal(labels, prev_labels):
                break  # назначения стабилизировались — центры уже финальны
            prev_labels = labels
            # обновление центров: взвешенные средние по кластерам
            counts = np.bincount(labels, weights=ww, minlength=k)
            sums = np.empty((k, dim), dtype=np.float64)
            for axis in range(dim):
                sums[:, axis] = np.bincount(labels, weights=Xw[:, axis], minlength=k)
            empty = counts <= 0
            if empty.any():
                # пустой кластер переезжает в самую дальнюю точку
                far_ranking = np.take_along_axis(d, labels[:, None], axis=1).ravel()
                far_ranking = far_ranking.astype(np.float64)
                far_ranking *= ww
                for c in np.flatnonzero(empty):
                    far = int(np.argmax(far_ranking))
                    sums[c] = Xw[far]
                    counts[c] = ww[far]
                    far_ranking[far] = -1.0
            new_centers = (sums / counts[:, None]).astype(np.float32)
            shift = float(((new_centers - centers).astype(np.float64) ** 2).sum())
            centers = new_centers
            if shift <= threshold:
                break
        # финальное присвоение — точная инерция полученных центров
        np.matmul(X, centers.T, out=d)
        d *= -2
        d += X2[:, None]
        d += np.einsum('ij,ij->i', centers, centers)
        labels = np.argmin(d, axis=1)
        inertia = float(np.dot(ww, np.take_along_axis(
            d, labels[:, None], axis=1).ravel().astype(np.float64)))
        if inertia < best_inertia:
            best_centers, best_inertia = centers, inertia

    return best_centers, best_inertia
