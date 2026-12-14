import tkinter as tk
from tkinter import messagebox

MAX_TILES = 20000          # 창이 멈추지 않도록 타일 개수 제한
MAX_PERIOD_STEPS = 500000  # 주기를 찾을 때 최대 몇 회차까지 돌려볼지


def cyclic_shift_left(val, shift, bit_size):
    """val을 bit_size 공간 안에서 shift만큼 왼쪽으로 순환 이동"""
    shift %= bit_size
    # 왼쪽으로 밀어낸 것과, 넘쳐서 오른쪽으로 들어올 것을 합침
    return ((val << shift) & ((1 << bit_size) - 1)) | (val >> (bit_size - shift))


def next_state(s, i, M, bit_size):
    """i회차의 시드 갱신 (원본 코드와 같은 계산)"""
    # 1. 왼쪽 순환 시프트
    shifted = cyclic_shift_left(s, i, bit_size)

    # 2. 짝수 회차면 XOR 후 비트 반전
    if i % 2 == 0:
        xor_val = shifted ^ s
        mask = (1 << bit_size) - 1
        s2 = xor_val ^ mask
    else:
        s2 = shifted

    # 3. s = s % M + s2 % M
    return (s % M) + (s2 % M)


def generate(min_val, max_val, seed, n):
    """난수 n개를 리스트로 반환"""
    M = max_val - min_val + 1
    bit_size = max(seed.bit_length(), 1)  # 처음 시드 기준으로 고정
    s, results = seed, []
    for i in range(1, n + 1):
        s = next_state(s, i, M, bit_size)
        results.append((s % M) + min_val)  # 최종 결과 범위 안착
    return results


def find_period(min_val, max_val, seed, n):
    """같은 (시드, 회차 위상)이 다시 나오는 지점으로 (반복 전 길이, 주기) 계산"""
    M = max_val - min_val + 1
    bit_size = max(seed.bit_length(), 1)
    phase = bit_size if bit_size % 2 == 0 else bit_size * 2
    s, seen = seed, {}
    for i in range(1, MAX_PERIOD_STEPS + 1):
        key = (s, i % phase)
        if key in seen:
            return seen[key] - 1, i - seen[key]
        seen[key] = i
        s = next_state(s, i, M, bit_size)
    return None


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
