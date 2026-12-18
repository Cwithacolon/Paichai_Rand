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
    PAD = 5                   # 타일 바깥 여백
    MIN_SIZE, MAX_SIZE = 2, 80  # 타일 크기(px) 범위
    MAX_COLS = 200            # 슬라이더 최대 칸 수
    # 입력값 슬라이더: (키, 이름, 기본값, 슬라이더 최소, 슬라이더 최대)
    # 슬라이더 범위를 넘는 값은 입력칸에 직접 쓰고 Enter
    FIELDS = [("min", "최솟값", 1, -500, 500),
              ("max", "최댓값", 10, -500, 500),
              ("seed", "시드", 17, 0, 10000),
              ("n", "횟수", 500, 1, 5000)]

    def __init__(self, root):
        root.title("난수 타일 보기 - 구버전 (원본)")
        root.geometry("900x800")

        self.results, self.lo, self.hi = [], 0, 1
        self.cols, self.auto_cols, self.size = 40, 40, 20
        self.manual_cols = False  # 가로 칸을 직접 골랐는지
        self.pending = None       # 예약된 다시 그리기

        # ----- 입력값: 숫자 입력 + ◀ 슬라이더 ▶ -----
        table = tk.Frame(root, padx=8, pady=4)
        table.pack(fill="x")
        table.columnconfigure(3, weight=1)  # 슬라이더 열이 남는 폭을 차지
        self.entries, self.sliders, self.pos = {}, {}, {}
        for row, (key, label, default, low, high) in enumerate(self.FIELDS):
            tk.Label(table, text=label, anchor="w").grid(row=row, column=0, sticky="w")
            entry = tk.Entry(table, width=8)
            entry.insert(0, str(default))
            entry.grid(row=row, column=1, padx=5)
            entry.bind("<Return>", lambda e: self.generate_tiles(keep_view=True))
            tk.Button(table, text="◀", pady=0,
                      command=lambda k=key: self.step_value(k, -1)).grid(row=row, column=2)
            slider = tk.Scale(table, from_=low, to=high, orient="horizontal",
                              showvalue=False,
                              command=lambda v, k=key: self.on_value_slider(k, v))
            slider.set(default)
            slider.grid(row=row, column=3, sticky="ew", padx=5)
            tk.Button(table, text="▶", pady=0,
                      command=lambda k=key: self.step_value(k, 1)).grid(row=row, column=4)
            self.entries[key], self.sliders[key], self.pos[key] = entry, slider, default

        # ----- 2줄: 가로 칸 (숫자 입력 + 슬라이더) -----
        row2 = tk.Frame(root, padx=8)
        row2.pack(fill="x")
        tk.Label(row2, text="가로 칸").pack(side="left")
        self.cols_entry = tk.Entry(row2, width=5)
        self.cols_entry.pack(side="left", padx=3)
        self.cols_entry.bind("<Return>", lambda e: self.apply_cols_entry())
        self.slider = tk.Scale(row2, from_=1, to=self.MAX_COLS, orient="horizontal",
                               showvalue=False, command=self.on_slider)
        self.slider.pack(side="left", fill="x", expand=True, padx=8)
        tk.Button(row2, text="자동", command=self.use_auto_cols).pack(side="left")

        # ----- 3줄: 확대/축소 -----
        row3 = tk.Frame(root, padx=8, pady=4)
        row3.pack(fill="x")
        for text, command in [("－ 축소", lambda: self.zoom(1 / 1.25)),
                              ("＋ 확대", lambda: self.zoom(1.25)),
                              ("화면 폭에 맞춤", self.fit_width)]:
            tk.Button(row3, text=text, command=command).pack(side="left", padx=(0, 5))
        self.zoom_label = tk.Label(row3)
        self.zoom_label.pack(side="left", padx=5)
        tk.Label(row3, text="Ctrl+휠: 확대/축소, 드래그: 이동").pack(side="right")

        self.stats = tk.Label(root, anchor="w", padx=8, font=("", 12, "bold"))
        self.stats.pack(fill="x")
        self.info = tk.Label(root, anchor="w", padx=8,
                             text="타일에 마우스를 올리면 값이 보입니다.")
        self.info.pack(fill="x")

        # ----- 타일 영역 -----
        frame = tk.Frame(root)
        frame.pack(fill="both", expand=True)
        self.canvas = tk.Canvas(frame, bg="#7a9cc6", highlightthickness=0)
        ybar = tk.Scrollbar(frame, orient="vertical", command=self.canvas.yview)
        xbar = tk.Scrollbar(frame, orient="horizontal", command=self.canvas.xview)
        self.canvas.configure(yscrollcommand=ybar.set, xscrollcommand=xbar.set)
        ybar.pack(side="right", fill="y")
        xbar.pack(side="bottom", fill="x")
        self.canvas.pack(side="left", fill="both", expand=True)

        c = self.canvas
        c.bind("<Motion>", self.on_motion)
        c.bind("<ButtonPress-1>", lambda e: c.scan_mark(e.x, e.y))
        c.bind("<B1-Motion>", lambda e: c.scan_dragto(e.x, e.y, gain=1))
        # 휠 이벤트는 Tk 버전/OS마다 달라서 두 방식을 모두 연결
        for seq in ("<MouseWheel>", "<Button-4>", "<Button-5>"):
            c.bind(seq, self.on_wheel)
        for seq in ("<Control-MouseWheel>", "<Control-Button-4>", "<Control-Button-5>"):
            c.bind(seq, self.on_ctrl_wheel)

        root.update_idletasks()
        self.generate_tiles()

    # ----- 생성과 그리기 -----
    def generate_tiles(self, keep_view=False):
        """keep_view=True면 확대 배율과 직접 고른 가로 칸을 유지"""
        try:
            v = {k: int(e.get()) for k, e in self.entries.items()}
        except ValueError:
            messagebox.showerror("입력 오류", "숫자(정수)만 입력해 주세요.")
            return
        lo, hi, seed, n = v["min"], v["max"], v["seed"], v["n"]
        if hi < lo or seed < 0 or not 1 <= n <= MAX_TILES:
            messagebox.showerror(
                "입력 오류", f"최댓값 ≥ 최솟값, 시드 ≥ 0, 1 ≤ 횟수 ≤ {MAX_TILES}")
            return

        self.results, self.lo, self.hi = generate(lo, hi, seed, n), lo, hi
        found = find_period(lo, hi, seed, n)
        average = sum(self.results) / n

        if found:
            start, period = found
            period_text = f"주기: {period}  (반복 전 {start}개)"
        else:
            period = 0
            period_text = "주기: 탐색 한도 안에서 못 찾음"
        # 자동 칸 수: 주기가 슬라이더 범위 안이면 한 줄 = 한 주기
        self.auto_cols = period if 2 <= period <= self.MAX_COLS else 40

        self.stats.config(text=f"평균: {average:.4f}   "
                               f"(이론상 중간값 {(lo + hi) / 2:.2f})   {period_text}")
        for key, value in v.items():  # 입력칸의 값을 슬라이더에도 반영
            self.sync_slider(key, value)
        if keep_view:
            if not self.manual_cols:
                self.set_cols(self.auto_cols)
            self.redraw()
        else:
            self.manual_cols = False
            self.set_cols(self.auto_cols)
            self.fit_width()

    def redraw(self):
        self.canvas.delete("all")
        size = self.size
        gap = 1 if size >= 6 else 0  # 작게 볼 때는 틈을 없앰
        for idx, value in enumerate(self.results):
            row, col = divmod(idx, self.cols)
            x, y = col * size + self.PAD, row * size + self.PAD
            self.canvas.create_rectangle(x, y, x + size - gap, y + size - gap,
                                         fill=gray(value, self.lo, self.hi), width=0)
        rows = -(-len(self.results) // self.cols)
        self.canvas.configure(scrollregion=(0, 0, self.cols * size + 2 * self.PAD,
                                            rows * size + 2 * self.PAD))
        self.zoom_label.config(text=f"타일 {size}px")

    # ----- 입력값 슬라이더 -----
    def sync_slider(self, key, value):
        low, high = next((f[3], f[4]) for f in self.FIELDS if f[0] == key)
        self.pos[key] = max(low, min(high, value))
        self.sliders[key].set(self.pos[key])

    def set_entry(self, key, value):
        self.entries[key].delete(0, "end")
        self.entries[key].insert(0, str(value))

    def change_value(self, key, value):
        self.set_entry(key, value)
        # 최솟값이 최댓값을 넘으면 상대 값을 같이 밀어줌
        if key in ("min", "max"):
            other = "max" if key == "min" else "min"
            try:
                current = int(self.entries[other].get())
            except ValueError:
                current = value
            if (key == "min" and value > current) or (key == "max" and value < current):
                self.set_entry(other, value)
                self.sync_slider(other, value)
        # 드래그 중 계산이 밀리지 않도록 잠깐 멈췄을 때 한 번만 다시 그림
        if self.pending:
            self.canvas.after_cancel(self.pending)
        self.pending = self.canvas.after(150, self.apply_values)

    def apply_values(self):
        self.pending = None
        self.generate_tiles(keep_view=True)

    def on_value_slider(self, key, text):
        value = int(float(text))
        # 코드에서 set 한 경우는 무시 (생성 중에는 pos가 아직 없을 수 있음)
        if key in self.pos and value != self.pos[key]:
            self.pos[key] = value
            self.change_value(key, value)

    def step_value(self, key, delta):
        try:
            value = int(self.entries[key].get()) + delta
        except ValueError:
            value = self.pos[key]
        if key == "seed":
            value = max(0, value)
        elif key == "n":
            value = max(1, min(MAX_TILES, value))
        self.sync_slider(key, value)
        self.change_value(key, value)

    # ----- 가로 칸 -----
    def set_cols(self, cols):
        self.cols = cols
        self.slider.set(min(cols, self.MAX_COLS))
        self.cols_entry.delete(0, "end")
        self.cols_entry.insert(0, str(cols))

    def on_slider(self, value):
        cols = int(float(value))
        # 코드에서 slider.set 한 경우(값이 이미 같음)는 무시
        if cols != min(self.cols, self.MAX_COLS):
            self.manual_cols = True
            self.set_cols(cols)
            self.redraw()

    def apply_cols_entry(self):
        try:
            cols = int(self.cols_entry.get())
        except ValueError:
            cols = -1
        if not 0 <= cols <= MAX_TILES:
            messagebox.showerror("입력 오류", "가로 칸은 0(자동) 이상의 정수입니다.")
            return
        self.manual_cols = cols != 0
        self.set_cols(cols or self.auto_cols)
        self.redraw()

    def use_auto_cols(self):
        self.manual_cols = False
        self.set_cols(self.auto_cols)
        self.redraw()

    # ----- 확대/축소 -----
    def zoom(self, factor, x=None, y=None):
        """(x, y) 지점을 고정한 채 확대/축소. 생략하면 화면 가운데"""
        c = self.canvas
        x = c.winfo_width() // 2 if x is None else x
        y = c.winfo_height() // 2 if y is None else y
        new = round(self.size * factor)
        if new == self.size:  # 작은 크기에서도 최소 1px은 변하게
            new += 1 if factor > 1 else -1
        new = max(self.MIN_SIZE, min(self.MAX_SIZE, new))
        if new == self.size:
            return
        col = (c.canvasx(x) - self.PAD) / self.size
        row = (c.canvasy(y) - self.PAD) / self.size
        self.size = new
        self.redraw()
        _, _, width, height = map(float, c.cget("scrollregion").split())
        c.xview_moveto(max(0, col * new + self.PAD - x) / width)
        c.yview_moveto(max(0, row * new + self.PAD - y) / height)

    def fit_width(self):
        width = max(self.canvas.winfo_width(), 800) - 2 * self.PAD
        self.size = max(self.MIN_SIZE, min(30, width // self.cols))
        self.redraw()
        self.canvas.xview_moveto(0)
        self.canvas.yview_moveto(0)

    # ----- 마우스 -----
    def on_motion(self, event):
        col = int((self.canvas.canvasx(event.x) - self.PAD) // self.size)
        row = int((self.canvas.canvasy(event.y) - self.PAD) // self.size)
        idx = row * self.cols + col
        if row >= 0 and 0 <= col < self.cols and idx < len(self.results):
            self.info.config(text=f"{idx + 1}회차 ({row + 1}줄 {col + 1}칸): "
                                  f"{self.results[idx]}")

    def on_wheel(self, event):
        up = event.num == 4 or event.delta > 0
        self.canvas.yview_scroll(-3 if up else 3, "units")

    def on_ctrl_wheel(self, event):
        up = event.num == 4 or event.delta > 0
        self.zoom(1.25 if up else 1 / 1.25, event.x, event.y)


if __name__ == "__main__":
    root = tk.Tk()
    App(root)
    root.mainloop()
