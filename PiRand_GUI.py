# ============================================================
# 난수 타일 보기
#  - 앞부분: 난수를 만드는 알고리즘
#  - 뒷부분(gray 함수부터): 화면(GUI)
# 주의: 같은 입력이면 항상 같은 결과가 나오는 '의사난수'이며 보안용이 아님
# ============================================================

import math                      # gcd(최대공약수) 계산에 사용
import tkinter as tk             # 창과 타일을 그리는 GUI 도구
from tkinter import messagebox   # 입력 오류 알림창

# ---------- 설정값 ----------
MAX_TILES = 20000          # 창이 멈추지 않도록 타일 개수 제한
MAX_PERIOD_STEPS = 500000  # 주기를 찾을 때 최대 몇 회차까지 돌려볼지
PI_LEN = 1000              # 사용할 원주율 소수점 아래 자릿수
CHUNK = 6                  # 한 번에 잘라 쓰는 자릿수


def cyclic_shift_left(val, shift, bit_size):
    """val을 bit_size 공간 안에서 shift만큼 왼쪽으로 순환 이동"""
    # 예: 5비트에서 17(10001)을 1칸 돌리면 3(00011)
    shift %= bit_size  # 한 바퀴(bit_size) 이상 도는 것은 같은 결과라서 생략

    # (1 << bit_size) - 1 : 1이 bit_size개 있는 수 (5비트면 11111)
    # 왼쪽 부분: 왼쪽으로 밀고, 범위를 넘친 비트는 잘라냄
    # 오른쪽 부분: 넘친 비트를 오른쪽 끝으로 가져옴
    # | (OR) 로 두 조각을 합침
    return ((val << shift) & ((1 << bit_size) - 1)) | (val >> (bit_size - shift))


def pi_digits(count):
    """원주율 소수점 아래 count자리 (마친 공식, 정수 연산만 사용)"""
    # 실수는 정밀도가 부족하므로, 아주 큰 정수를 곱해서 정수로만 계산
    # +10 은 계산 오차를 막기 위한 여유 자릿수
    one = 10 ** (count + 10)

    def arctan_inv(x):
        # arctan(1/x) = 1/x - 1/(3x^3) + 1/(5x^5) - ...
        term = total = one // x  # term: 1/x^k, total: 지금까지의 합
        k, sign = 1, 1           # k: 분모의 홀수, sign: 더할지 뺄지
        while term:              # term이 0이 되면 더 더해도 변화 없음
            term //= x * x       # x의 지수를 2 늘림
            k += 2
            sign = -sign         # +, - 를 번갈아 적용
            total += sign * (term // k)
        return total

    # 마친 공식: pi = 16*arctan(1/5) - 4*arctan(1/239)
    pi = 16 * arctan_inv(5) - 4 * arctan_inv(239)

    # 여유 10자리를 버리고, 맨 앞의 "3"을 뺀 문자열을 반환
    return str(pi // 10 ** 10)[1:]


PI = pi_digits(PI_LEN)  # 프로그램 시작 때 한 번만 계산 ("14159265...")


def setup(min_val, max_val, seed, n):
    """네 입력값으로 비트 크기, 시작 위치, 이동 간격을 정함"""
    M = max_val - min_val + 1  # 나올 수 있는 값의 개수 (1~10이면 10)

    # 비트 크기: 시드와 '시드가 가질 수 있는 최댓값(2M-2)'이 모두 들어가게
    bit_size = max(seed.bit_length(), (2 * M - 2).bit_length(), 1)

    # 원주율을 처음 읽을 위치 (31, 17, 13, 7은 임의로 고른 수)
    start = (31 * seed + 17 * min_val + 13 * max_val + 7 * n) % PI_LEN

    # 회차마다 이동할 간격 (홀수로 만듦)
    step = 2 * ((seed + min_val + max_val + n) % 500) + 1

    # step과 1000이 서로소여야 1000개 위치를 모두 한 번씩 방문함
    while math.gcd(step, PI_LEN) != 1:
        step += 2
    return M, bit_size, start, step


def next_state(s, i, M, bit_size, start, step):
    """i회차의 시드 갱신: 현재 시드 s를 받아 다음 시드를 반환"""
    # 1. 이번 회차에 읽을 원주율 위치 (끝을 넘으면 처음으로)
    pos = (start + (i - 1) * step) % PI_LEN

    # 2. 그 위치부터 6자리를 정수로 (끝에 걸리면 앞에서 이어 읽음)
    p = int((PI + PI[:CHUNK])[pos:pos + CHUNK])

    # 3. 시드에 더하고, bit_size를 넘는 비트는 버림
    mask = (1 << bit_size) - 1  # 1이 bit_size개 있는 수
    t = (s + p) & mask

    # 4. i칸 순환 시프트
    shifted = cyclic_shift_left(t, i, bit_size)

    # 5. 짝수 회차: XOR(^) 후 mask와 다시 XOR해서 비트 반전
    #    홀수 회차: 시프트한 값을 그대로 사용
    s2 = (shifted ^ t) ^ mask if i % 2 == 0 else shifted

    # 6. 새 시드 = 이전 시드의 나머지 + 섞은 값의 나머지 (최대 2M-2)
    return (s % M) + (s2 % M)


def generate(min_val, max_val, seed, n):
    """난수 n개를 리스트로 반환"""
    M, bit_size, start, step = setup(min_val, max_val, seed, n)
    s, results = seed, []  # s: 현재 시드, results: 결과 모음
    for i in range(1, n + 1):  # 1회차부터 n회차까지
        s = next_state(s, i, M, bit_size, start, step)
        results.append((s % M) + min_val)  # min~max 범위로 맞춤
    return results


def find_period(min_val, max_val, seed, n):
    """(시드, 회차 위상)이 다시 나오면 그때부터 반복. (반복 전 길이, 주기) 반환"""
    M, bit_size, start, step = setup(min_val, max_val, seed, n)

    # 회전(bit_size), 짝홀(2), 원주율 위치(PI_LEN)가 모두 같아지는 간격
    # = 세 수의 최소공배수
    phase = 1
    for x in (bit_size, 2, PI_LEN):
        phase = phase * x // math.gcd(phase, x)

    s, seen = seed, {}  # seen: 이미 나온 상태 -> 처음 나온 회차
    for i in range(1, MAX_PERIOD_STEPS + 1):
        key = (s, i % phase)  # 이 둘이 같으면 이후 결과도 똑같이 흘러감
        if key in seen:
            # (반복이 시작되기 전 개수, 반복 주기)
            return seen[key] - 1, i - seen[key]
        seen[key] = i
        s = next_state(s, i, M, bit_size, start, step)
    return None  # 한도 안에서 못 찾음


def gray(value, min_val, max_val):
    """최솟값 = 흰색, 최댓값 = 검은색"""
    ratio = (value - min_val) / (max_val - min_val) if max_val > min_val else 0
    level = round(255 * (1 - ratio))
    return f"#{level:02x}{level:02x}{level:02x}"


class App:
    def __init__(self, root):
        root.title("난수 타일 보기")
        root.geometry("900x650")

        top = tk.Frame(root, padx=8, pady=8)
        top.pack(fill="x")
        self.entries = {}
        fields = [("min", "최솟값", "1"), ("max", "최댓값", "10"),
                  ("seed", "시드", "17"), ("n", "횟수", "500"),
                  ("cols", "가로 칸(0=자동)", "0")]
        for key, label, default in fields:
            tk.Label(top, text=label).pack(side="left")
            entry = tk.Entry(top, width=7)
            entry.insert(0, default)
            entry.pack(side="left", padx=(3, 10))
            entry.bind("<Return>", lambda e: self.draw())
            self.entries[key] = entry
        tk.Button(top, text="생성", command=self.draw).pack(side="left")

        self.stats = tk.Label(root, anchor="w", padx=8, font=("", 12, "bold"))
        self.stats.pack(fill="x")
        self.info = tk.Label(root, anchor="w", padx=8,
                             text="타일에 마우스를 올리면 값이 보입니다.")
        self.info.pack(fill="x")

        frame = tk.Frame(root)
        frame.pack(fill="both", expand=True)
        self.canvas = tk.Canvas(frame, bg="#7a9cc6", highlightthickness=0)
        ybar = tk.Scrollbar(frame, orient="vertical", command=self.canvas.yview)
        xbar = tk.Scrollbar(frame, orient="horizontal", command=self.canvas.xview)
        self.canvas.configure(yscrollcommand=ybar.set, xscrollcommand=xbar.set)
        ybar.pack(side="right", fill="y")
        xbar.pack(side="bottom", fill="x")
        self.canvas.pack(side="left", fill="both", expand=True)

        self.draw()

    def draw(self):
        try:
            v = {k: int(e.get()) for k, e in self.entries.items()}
        except ValueError:
            messagebox.showerror("입력 오류", "숫자(정수)만 입력해 주세요.")
            return
        lo, hi, seed, n, cols = v["min"], v["max"], v["seed"], v["n"], v["cols"]
        if hi < lo or seed < 0 or not 1 <= n <= MAX_TILES or cols < 0:
            messagebox.showerror(
                "입력 오류",
                f"최댓값 ≥ 최솟값, 시드 ≥ 0, 1 ≤ 횟수 ≤ {MAX_TILES}, 가로 칸 ≥ 0")
            return

        results = generate(lo, hi, seed, n)
        found = find_period(lo, hi, seed, n)
        average = sum(results) / n

        if found:
            start, period = found
            period_text = f"주기: {period}  (반복 전 {start}개)"
        else:
            start, period = 0, 0
            period_text = "주기: 탐색 한도 안에서 못 찾음"

        # 자동: 주기가 적당하면 한 줄 = 한 주기
        if cols == 0:
            cols = period if 2 <= period <= 100 else 40

        self.stats.config(
            text=f"평균: {average:.4f}   (이론상 중간값 {(lo + hi) / 2:.2f})   "
                 f"{period_text}   한 줄: {cols}칸")

        size = max(8, min(30, 860 // cols))
        self.canvas.delete("all")
        for idx, value in enumerate(results):
            row, col = divmod(idx, cols)
            x, y = col * size + 5, row * size + 5
            tile = self.canvas.create_rectangle(
                x, y, x + size - 1, y + size - 1,
                fill=gray(value, lo, hi), outline="")
            self.canvas.tag_bind(
                tile, "<Enter>",
                lambda e, i=idx + 1, val=value:
                    self.info.config(text=f"{i}회차: {val}"))
        self.canvas.configure(scrollregion=self.canvas.bbox("all"))
        self.canvas.xview_moveto(0)
        self.canvas.yview_moveto(0)


if __name__ == "__main__":
    root = tk.Tk()
    App(root)
    root.mainloop()
