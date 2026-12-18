"""작은 선형계획 풀이기: 2단계 심플렉스(표준 라이브러리만).

minimize c·x  s.t.  A_eq x = b_eq,  A_ub x <= b_ub,  x >= 0

scipy 가 있으면 scipy.optimize.linprog(HiGHS)를 쓰고, 없으면 아래 구현을 쓴다.
규모(수백 변수·수백 제약)에 맞춘 밀집 표 방식이며, 퇴화 순환은 Bland 규칙으로 막는다.
"""
from __future__ import annotations

EPS = 1e-9
PIV_TOL = 1e-9   # 비율 검사에 쓸 최소 피벗 원소
RC_TOL = 1e-9    # 축소 비용 음수 판정


class LPResult:
    def __init__(self, status: str, x=None, fun=None, message: str = ""):
        self.status, self.x, self.fun, self.message = status, x, fun, message

    @property
    def ok(self) -> bool:
        return self.status == "optimal"


def solve(c, A_eq=(), b_eq=(), A_ub=(), b_ub=(), use_scipy: bool = True) -> LPResult:
    n = len(c)
    if use_scipy:
        try:
            from scipy.optimize import linprog  # type: ignore
        except ImportError:
            pass
        else:
            r = linprog(c, A_ub=[list(a) for a in A_ub] or None, b_ub=list(b_ub) or None,
                        A_eq=[list(a) for a in A_eq] or None, b_eq=list(b_eq) or None,
                        bounds=[(0, None)] * n, method="highs")
            if r.status == 0:
                return LPResult("optimal", list(r.x), float(r.fun))
            return LPResult({2: "infeasible", 3: "unbounded"}.get(r.status, "error"), message=r.message)
    return _simplex(c, A_eq, b_eq, A_ub, b_ub)


def _simplex(c, A_eq, b_eq, A_ub, b_ub) -> LPResult:
    n = len(c)
    rows = []  # (계수, 우변)
    n_slack = len(A_ub)
    for k, (a, b) in enumerate(zip(A_ub, b_ub)):
        row = list(a) + [0.0] * n_slack
        row[n + k] = 1.0
        rows.append((row, float(b)))
    for a, b in zip(A_eq, b_eq):
        rows.append((list(a) + [0.0] * n_slack, float(b)))
    m = len(rows)
    nv = n + n_slack
    # 우변을 음이 아니게
    T = []
    for row, b in rows:
        if b < 0:
            row, b = [-v for v in row], -b
        T.append(row + [0.0] * m + [b])  # 인공변수 m개
    for i in range(m):
        T[i][nv + i] = 1.0
    basis = [nv + i for i in range(m)]
    width = nv + m

    def pivot(r, col):
        pr = T[r]
        pv = pr[col]
        inv = 1.0 / pv
        for j in range(width + 1):
            pr[j] *= inv
        for i in range(m):
            if i != r:
                f = T[i][col]
                if f != 0.0:
                    Ti = T[i]
                    for j in range(width + 1):
                        if pr[j] != 0.0:
                            Ti[j] -= f * pr[j]
        basis[r] = col

    def run(cost, allowed):
        # 축소 비용 행
        z = [0.0] * (width + 1)
        for j in range(width + 1):
            z[j] = (cost[j] if j < width else 0.0) - sum(cost[basis[i]] * T[i][j] for i in range(m))
        degenerate = 0
        bland = False  # 퇴화가 이어지면 Bland 규칙으로 바꾸고 끝까지 유지(순환 방지)
        for _ in range(max(5000, 50 * (m + width))):
            col = -1
            if bland:
                for j in allowed:
                    if z[j] < -RC_TOL:
                        col = j
                        break
            else:
                best = -RC_TOL
                for j in allowed:
                    if z[j] < best:
                        col, best = j, z[j]
            if col < 0:
                return "optimal"
            r, ratio = -1, None
            for i in range(m):
                a = T[i][col]
                if a > PIV_TOL:
                    q = T[i][width] / a
                    if ratio is None or q < ratio - 1e-12 or (q <= ratio + 1e-12 and basis[i] < basis[r]):
                        r, ratio = i, q
            if r < 0:
                return "unbounded"
            if ratio <= 1e-12:
                degenerate += 1
                if degenerate > 20:
                    bland = True
            else:
                degenerate = 0
            pivot(r, col)
            f = z[col]
            pr = T[r]
            for j in range(width + 1):
                if pr[j] != 0.0:
                    z[j] -= f * pr[j]
        return "iteration_limit"

    # 1단계: 인공변수 합 최소화
    cost1 = [0.0] * nv + [1.0] * m
    st = run(cost1, range(width))
    infeas = sum(T[i][width] for i in range(m) if basis[i] >= nv)
    if st != "optimal" or infeas > 1e-7:
        return LPResult("infeasible", message=f"phase1 {st}, residual {infeas:g}")
    # 기저에 남은 인공변수 몰아내기
    for i in range(m):
        if basis[i] >= nv:
            for j in range(nv):
                if abs(T[i][j]) > EPS:
                    pivot(i, j)
                    break
    # 2단계
    cost2 = list(c) + [0.0] * n_slack + [0.0] * m
    allowed = [j for j in range(nv)]
    # 인공변수가 기저에 남은 행(중복 제약)은 그대로 둔다(값 0, 진입 금지)
    st = run(cost2, allowed)
    if st != "optimal":
        return LPResult(st)
    x = [0.0] * nv
    for i in range(m):
        if basis[i] < nv:
            x[basis[i]] = T[i][width]
    xs = x[:n]
    return LPResult("optimal", xs, sum(ci * xi for ci, xi in zip(c, xs)))
