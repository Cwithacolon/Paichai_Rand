# ============================================================
# 난수 타일 보기 (원주율 버전)
#  - 앞부분: 난수를 만드는 알고리즘 (원주율 숫자 + 비트 순환 시프트 + XOR)
#  - 뒷부분(gray 함수부터): 화면(GUI)
#  - 최솟값 / 최댓값 / 시드 / 가로 칸을 모두 숫자칸 + 슬라이더로 조절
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
    # 실수(float)는 정밀도가 약 16자리뿐이라 1000자리를 못 구함
    # 그래서 '1'을 10^(count+10) 이라는 아주 큰 정수로 두고 정수로만 계산
    # (고정소수점 방식: 소수점이 count+10 자리 뒤에 있다고 약속하는 것)
    # +10 은 나눗셈 버림으로 생기는 오차가 앞자리까지 번지지 않게 하는 여유 자릿수
    one = 10 ** (count + 10)

    def arctan_inv(x):
        # arctan(1/x) = 1/x - 1/(3x^3) + 1/(5x^5) - ...  (테일러 급수)
        # x가 5, 239처럼 크면 항이 빠르게 작아져서 금방 끝남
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
    # → 입력이 하나만 바뀌어도 시작 위치가 크게 달라짐
    start = (31 * seed + 17 * min_val + 13 * max_val + 7 * n) % PI_LEN

    # 회차마다 이동할 간격 (2*x+1 꼴이라 항상 홀수, 1~999)
    step = 2 * ((seed + min_val + max_val + n) % 500) + 1

    # step과 1000이 서로소여야 1000개 위치를 모두 한 번씩 방문함
    # 1000 = 2^3 * 5^3 이고 step은 이미 홀수이므로, 5의 배수만 피하면 됨
    while math.gcd(step, PI_LEN) != 1:
        step += 2
    return M, bit_size, start, step


def next_state(s, i, M, bit_size, start, step):
    """i회차의 시드 갱신: 현재 시드 s를 받아 다음 시드를 반환"""
    # 1. 이번 회차에 읽을 원주율 위치 (끝을 넘으면 처음으로)
    pos = (start + (i - 1) * step) % PI_LEN

    # 2. 그 위치부터 6자리를 정수로 (끝에 걸리면 앞에서 이어 읽음)
    #    예: pos=998 이면 PI[998], PI[999], PI[0], PI[1], ... 6글자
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
    # = 세 수의 최소공배수 (lcm(a, b) = a * b / gcd(a, b))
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


# ============================================================
# 여기부터 화면(GUI) 부분
# ============================================================

def gray(value, min_val, max_val):
    """값을 회색 단계로 바꿈: 최솟값 = 흰색, 최댓값 = 검은색"""
    # ratio: 0(최솟값) ~ 1(최댓값) 사이의 비율
    # 최솟값과 최댓값이 같으면 나눗셈이 안 되므로 0으로 둠
    ratio = (value - min_val) / (max_val - min_val) if max_val > min_val else 0
    level = round(255 * (1 - ratio))  # 255(흰색) ~ 0(검은색)
    # R, G, B를 모두 같은 값으로 주면 회색이 됨 (예: #808080)
    return f"#{level:02x}{level:02x}{level:02x}"


class App:
    # ---------- 화면 설정값 ----------
    PAD = 5                      # 타일 바깥 여백(px)
    MIN_SIZE, MAX_SIZE = 2, 80   # 타일 크기(px) 범위
    MAX_COLS = 200               # '가로 칸' 슬라이더의 최대 칸 수
    DEBOUNCE_MS = 150            # 슬라이더를 멈추고 몇 ms 뒤에 다시 계산할지

    # 슬라이더로 움직일 수 있는 범위 (슬라이더 왼쪽 끝, 오른쪽 끝)
    # 이 범위를 벗어나는 값도 숫자 입력칸에 직접 쓰면 사용할 수 있음
    # (그럴 때 슬라이더 손잡이는 가장 가까운 끝에 붙어 있음)
    SLIDER_RANGE = {
        "min": (0, 1000),     # 최솟값 슬라이더
        "max": (0, 1000),     # 최댓값 슬라이더
        "seed": (0, 10000),   # 시드 슬라이더
    }

    # 슬라이더 줄 목록: (내부 이름, 화면에 보일 이름, 처음 값)
    VALUE_ROWS = [("min", "최솟값", 1), ("max", "최댓값", 10), ("seed", "시드", 17)]

    def __init__(self, root):
        root.title("난수 타일 보기")
        root.geometry("900x760")

        # ---------- 프로그램이 기억하는 상태 ----------
        self.results = []          # 마지막으로 만든 난수 목록
        self.lo, self.hi = 0, 1    # 마지막으로 그린 최솟값/최댓값 (색 계산용)
        self.cols = 40             # 지금 가로 칸 수
        self.auto_cols = 40        # '자동'일 때 쓸 가로 칸 수 (주기 길이)
        self.size = 20             # 타일 한 칸 크기(px)
        self.manual_cols = False   # 가로 칸을 사용자가 직접 골랐는지
        self.pending = None        # 예약해 둔 '다시 계산' 작업 (디바운스용)

        self.entries = {}          # 이름 -> 숫자 입력칸
        self.sliders = {}          # 이름 -> 슬라이더
        # 이름 -> '코드가 알고 있는' 슬라이더 위치
        # 코드에서 slider.set()을 하면 슬라이더 콜백이 또 불리는데,
        # 그 값이 여기 저장된 값과 같으면 '사용자가 움직인 게 아니구나' 하고 무시함
        self.slider_pos = {}

        # ----- 1줄: 횟수 입력 + 생성 버튼 -----
        top = tk.Frame(root, padx=8, pady=6)
        top.pack(fill="x")
        tk.Label(top, text="횟수").pack(side="left")
        n_entry = tk.Entry(top, width=8)
        n_entry.insert(0, "500")
        n_entry.pack(side="left", padx=(3, 10))
        # 입력칸에서 Enter를 누르면 새로 생성
        n_entry.bind("<Return>", lambda e: self.generate_tiles())
        self.entries["n"] = n_entry
        tk.Button(top, text="생성", command=self.generate_tiles).pack(side="left")
        tk.Label(top, text="(숫자칸에 쓰고 Enter, 또는 슬라이더/◀▶로 조절)").pack(side="left", padx=10)

        # ----- 2~4줄: 최솟값 / 최댓값 / 시드 (숫자 입력 + ◀ 슬라이더 ▶) -----
        for key, label, default in self.VALUE_ROWS:
            self.make_value_row(root, key, label, default)

        # ----- 5줄: 가로 칸 (숫자 입력 + 슬라이더 + 자동 버튼) -----
        row_cols = tk.Frame(root, padx=8)
        row_cols.pack(fill="x")
        tk.Label(row_cols, text="가로 칸", width=6, anchor="w").pack(side="left")
        self.cols_entry = tk.Entry(row_cols, width=8)
        self.cols_entry.pack(side="left", padx=3)
        self.cols_entry.bind("<Return>", lambda e: self.apply_cols_entry())
        self.slider = tk.Scale(row_cols, from_=1, to=self.MAX_COLS, orient="horizontal",
                               showvalue=False, command=self.on_slider)
        self.slider.pack(side="left", fill="x", expand=True, padx=8)
        tk.Button(row_cols, text="자동", command=self.use_auto_cols).pack(side="left")

        # ----- 6줄: 확대/축소 -----
        row_zoom = tk.Frame(root, padx=8, pady=4)
        row_zoom.pack(fill="x")
        for text, command in [("－ 축소", lambda: self.zoom(1 / 1.25)),
                              ("＋ 확대", lambda: self.zoom(1.25)),
                              ("화면 폭에 맞춤", self.fit_width)]:
            tk.Button(row_zoom, text=text, command=command).pack(side="left", padx=(0, 5))
        self.zoom_label = tk.Label(row_zoom)   # "타일 20px" 같은 글자
        self.zoom_label.pack(side="left", padx=5)
        tk.Label(row_zoom, text="Ctrl+휠: 확대/축소, 드래그: 이동").pack(side="right")

        # ----- 통계 줄(평균, 주기)과 안내 줄(마우스 위치의 값) -----
        self.stats = tk.Label(root, anchor="w", padx=8, font=("", 12, "bold"))
        self.stats.pack(fill="x")
        self.info = tk.Label(root, anchor="w", padx=8,
                             text="타일에 마우스를 올리면 값이 보입니다.")
        self.info.pack(fill="x")

        # ----- 타일을 그리는 캔버스 + 스크롤바 -----
        frame = tk.Frame(root)
        frame.pack(fill="both", expand=True)
        self.canvas = tk.Canvas(frame, bg="#7a9cc6", highlightthickness=0)
        ybar = tk.Scrollbar(frame, orient="vertical", command=self.canvas.yview)
        xbar = tk.Scrollbar(frame, orient="horizontal", command=self.canvas.xview)
        self.canvas.configure(yscrollcommand=ybar.set, xscrollcommand=xbar.set)
        ybar.pack(side="right", fill="y")
        xbar.pack(side="bottom", fill="x")
        self.canvas.pack(side="left", fill="both", expand=True)

        # ----- 마우스 동작 연결 -----
        c = self.canvas
        c.bind("<Motion>", self.on_motion)                                  # 값 보기
        c.bind("<ButtonPress-1>", lambda e: c.scan_mark(e.x, e.y))          # 드래그 시작점
        c.bind("<B1-Motion>", lambda e: c.scan_dragto(e.x, e.y, gain=1))    # 드래그로 이동
        # 휠 이벤트는 Tk 버전/OS마다 달라서 두 방식을 모두 연결
        # (Windows/macOS: <MouseWheel>, 리눅스: <Button-4>/<Button-5>)
        for seq in ("<MouseWheel>", "<Button-4>", "<Button-5>"):
            c.bind(seq, self.on_wheel)
        for seq in ("<Control-MouseWheel>", "<Control-Button-4>", "<Control-Button-5>"):
            c.bind(seq, self.on_ctrl_wheel)

        root.update_idletasks()   # 창 크기가 정해진 뒤에 그려야 폭 맞춤이 정확함
        self.generate_tiles()     # 처음 화면 그리기

    def make_value_row(self, root, key, label, default):
        """'이름 [숫자칸] ◀ ====슬라이더==== ▶' 한 줄을 만듦 (최솟값/최댓값/시드 공용)"""
        row = tk.Frame(root, padx=8)
        row.pack(fill="x")
        # width=6 으로 이름 칸 폭을 맞춰서 슬라이더들이 세로로 가지런히 정렬되게 함
        tk.Label(row, text=label, width=6, anchor="w").pack(side="left")

        # 숫자 입력칸: 직접 쓰고 Enter 누르면 새로 생성
        entry = tk.Entry(row, width=8)
        entry.insert(0, str(default))
        entry.pack(side="left", padx=3)
        entry.bind("<Return>", lambda e: self.generate_tiles())
        self.entries[key] = entry

        # ◀ 버튼: 1 감소
        tk.Button(row, text="◀", command=lambda: self.step_value(key, -1)).pack(side="left", padx=3)

        # 슬라이더: 움직이면 on_value_slider(key, 값)이 불림
        lo, hi = self.SLIDER_RANGE[key]
        slider = tk.Scale(row, from_=lo, to=hi, orient="horizontal", showvalue=False,
                          command=lambda value: self.on_value_slider(key, value))
        # 먼저 '코드가 아는 위치'를 저장한 다음 set 해야 콜백에서 무시됨
        self.slider_pos[key] = self.clamp_to_slider(key, default)
        slider.set(self.slider_pos[key])
        slider.pack(side="left", fill="x", expand=True, padx=5)
        self.sliders[key] = slider

        # ▶ 버튼: 1 증가
        tk.Button(row, text="▶", command=lambda: self.step_value(key, 1)).pack(side="left")

    # ============================================================
    # 생성과 그리기
    # ============================================================
    def generate_tiles(self, keep_view=False):
        """입력칸 값을 읽어 난수를 만들고 화면을 갱신
        keep_view=True 이면 확대 배율과 직접 고른 가로 칸을 그대로 유지
        (슬라이더로 조절할 때는 True, 생성 버튼/Enter는 False)"""
        # 1. 입력칸의 글자를 정수로 바꿈
        try:
            v = {k: int(e.get()) for k, e in self.entries.items()}
        except ValueError:
            messagebox.showerror("입력 오류", "숫자(정수)만 입력해 주세요.")
            return
        lo, hi, seed, n = v["min"], v["max"], v["seed"], v["n"]

        # 2. 값이 올바른지 확인
        if hi < lo or seed < 0 or not 1 <= n <= MAX_TILES:
            messagebox.showerror(
                "입력 오류", f"최댓값 ≥ 최솟값, 시드 ≥ 0, 1 ≤ 횟수 ≤ {MAX_TILES}")
            return

        # 3. 난수 만들기 + 주기 찾기 + 평균 계산
        self.results, self.lo, self.hi = generate(lo, hi, seed, n), lo, hi
        found = find_period(lo, hi, seed, n)
        average = sum(self.results) / n

        if found:
            start, period = found
            period_text = f"주기: {period}  (반복 전 {start}개)"
        else:
            period = 0
            period_text = "주기: 탐색 한도 안에서 못 찾음"

        # 4. 자동 칸 수: 주기가 슬라이더 범위 안이면 '한 줄 = 한 주기'로 맞춤
        #    그러면 같은 무늬가 세로로 줄지어 보여서 반복이 눈에 잘 띔
        self.auto_cols = period if 2 <= period <= self.MAX_COLS else 40

        self.stats.config(text=f"평균: {average:.4f}   "
                               f"(이론상 중간값 {(lo + hi) / 2:.2f})   {period_text}")

        # 5. 숫자칸에 직접 쓴 값과 슬라이더 위치가 일치하도록 맞춤
        for key in ("min", "max", "seed"):
            self.sync_slider(key, v[key])

        # 6. 그리기
        if keep_view:
            if not self.manual_cols:   # 칸 수를 직접 고르지 않았다면 자동 칸 수 사용
                self.set_cols(self.auto_cols)
            self.redraw()
        else:
            self.manual_cols = False
            self.set_cols(self.auto_cols)
            self.fit_width()           # 새로 생성할 때는 화면 폭에 맞춰 다시 배치

    def redraw(self):
        """self.results를 타일로 다시 그림"""
        self.canvas.delete("all")      # 이전 타일 모두 지우기
        size = self.size
        gap = 1 if size >= 6 else 0    # 작게 볼 때는 타일 사이 틈을 없앰
        for idx, value in enumerate(self.results):
            row, col = divmod(idx, self.cols)    # idx번째 → (몇째 줄, 몇째 칸)
            x, y = col * size + self.PAD, row * size + self.PAD
            self.canvas.create_rectangle(x, y, x + size - gap, y + size - gap,
                                         fill=gray(value, self.lo, self.hi), width=0)
        rows = -(-len(self.results) // self.cols)   # 올림 나눗셈: 필요한 줄 수
        # 스크롤할 수 있는 전체 영역 크기 지정
        self.canvas.configure(scrollregion=(0, 0, self.cols * size + 2 * self.PAD,
                                            rows * size + 2 * self.PAD))
        self.zoom_label.config(text=f"타일 {size}px")

    # ============================================================
    # 최솟값 / 최댓값 / 시드 슬라이더
    # ============================================================
    def read_int(self, key):
        """입력칸 값을 정수로 읽음. 숫자가 아니면 None"""
        try:
            return int(self.entries[key].get())
        except ValueError:
            return None

    def set_entry(self, key, value):
        """입력칸 내용을 value로 바꿈"""
        entry = self.entries[key]
        entry.delete(0, "end")
        entry.insert(0, str(value))

    def clamp_to_slider(self, key, value):
        """value를 슬라이더 범위 안으로 잘라냄 (범위 밖이면 가까운 끝으로)"""
        lo, hi = self.SLIDER_RANGE[key]
        return max(lo, min(hi, value))

    def sync_slider(self, key, value):
        """코드에서 슬라이더 손잡이를 value 위치로 옮김"""
        pos = self.clamp_to_slider(key, value)
        # 먼저 위치를 기억해 두면, set() 때문에 불리는 콜백이 '같은 값'이라 무시됨
        self.slider_pos[key] = pos
        self.sliders[key].set(pos)

    def on_value_slider(self, key, value):
        """사용자가 슬라이더를 움직일 때마다 불림 (드래그 중에는 계속 불림)"""
        val = int(float(value))   # Scale은 값을 문자열로 넘겨줌
        if val == self.slider_pos[key]:
            return                # 코드에서 set 한 경우(값이 이미 같음)는 무시
        self.slider_pos[key] = val
        self.change_value(key, val)

    def step_value(self, key, delta):
        """◀ ▶ 버튼: 지금 값에서 delta만큼 더하거나 뺌"""
        current = self.read_int(key)
        if current is None:       # 입력칸이 이상하면 슬라이더 위치를 기준으로
            current = self.slider_pos[key]
        value = current + delta
        if key == "seed":
            value = max(0, value) # 시드는 0 이상만 허용
        self.sync_slider(key, value)
        self.change_value(key, value)

    def change_value(self, key, value):
        """key의 값을 value로 바꾸고, 잠시 뒤 다시 계산하도록 예약"""
        self.set_entry(key, value)

        # 최솟값이 최댓값을 넘어가면 오류가 나므로, 반대쪽 값을 같이 끌고 감
        # 예) 최댓값이 10인데 최솟값 슬라이더를 15로 → 최댓값도 15
        if key in ("min", "max"):
            lo, hi = self.read_int("min"), self.read_int("max")
            if lo is not None and hi is not None and lo > hi:
                other = "max" if key == "min" else "min"
                self.set_entry(other, value)
                self.sync_slider(other, value)

        self.schedule_update()

    def schedule_update(self):
        """디바운스: 드래그 중에는 계산을 미루고, 손을 잠깐 멈췄을 때 한 번만 계산
        (슬라이더가 움직일 때마다 바로 계산하면 화면이 버벅이기 때문)"""
        if self.pending:                          # 이미 예약된 계산이 있으면 취소
            self.canvas.after_cancel(self.pending)
        self.pending = self.canvas.after(self.DEBOUNCE_MS, self.apply_pending)

    def apply_pending(self):
        """예약해 둔 시간이 되면 실제로 다시 계산"""
        self.pending = None
        self.generate_tiles(keep_view=True)

    # ============================================================
    # 가로 칸
    # ============================================================
    def set_cols(self, cols):
        """가로 칸 수를 바꾸고 슬라이더와 입력칸에도 반영"""
        self.cols = cols
        self.slider.set(min(cols, self.MAX_COLS))
        self.cols_entry.delete(0, "end")
        self.cols_entry.insert(0, str(cols))

    def on_slider(self, value):
        """가로 칸 슬라이더를 움직일 때 (계산은 필요 없고 다시 그리기만 하면 됨)"""
        cols = int(float(value))
        # 코드에서 slider.set 한 경우(값이 이미 같음)는 무시
        if cols != min(self.cols, self.MAX_COLS):
            self.manual_cols = True
            self.set_cols(cols)
            self.redraw()

    def apply_cols_entry(self):
        """가로 칸 입력칸에서 Enter: 0이면 자동, 그 외에는 그 칸 수로"""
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
        """'자동' 버튼: 주기 길이에 맞춘 칸 수로 되돌림"""
        self.manual_cols = False
        self.set_cols(self.auto_cols)
        self.redraw()

    # ============================================================
    # 확대/축소
    # ============================================================
    def zoom(self, factor, x=None, y=None):
        """(x, y) 지점을 고정한 채 확대/축소. 생략하면 화면 가운데 기준"""
        c = self.canvas
        x = c.winfo_width() // 2 if x is None else x
        y = c.winfo_height() // 2 if y is None else y
        new = round(self.size * factor)
        if new == self.size:      # 작은 크기에서도 최소 1px은 변하게
            new += 1 if factor > 1 else -1
        new = max(self.MIN_SIZE, min(self.MAX_SIZE, new))
        if new == self.size:      # 이미 최대/최소 크기면 아무것도 안 함
            return
        # 확대 전: 마우스 아래가 몇째 칸/줄인지 (소수점까지) 기억
        col = (c.canvasx(x) - self.PAD) / self.size
        row = (c.canvasy(y) - self.PAD) / self.size
        self.size = new
        self.redraw()
        # 확대 후: 같은 칸/줄이 다시 마우스 아래에 오도록 스크롤 위치 조정
        _, _, width, height = map(float, c.cget("scrollregion").split())
        c.xview_moveto(max(0, col * new + self.PAD - x) / width)
        c.yview_moveto(max(0, row * new + self.PAD - y) / height)

    def fit_width(self):
        """가로 칸 수가 화면 폭에 꽉 차도록 타일 크기를 정함 (최대 30px)"""
        width = max(self.canvas.winfo_width(), 800) - 2 * self.PAD
        self.size = max(self.MIN_SIZE, min(30, width // self.cols))
        self.redraw()
        self.canvas.xview_moveto(0)   # 왼쪽 위로 스크롤
        self.canvas.yview_moveto(0)

    # ============================================================
    # 마우스
    # ============================================================
    def on_motion(self, event):
        """마우스 아래 타일의 회차와 값을 안내 줄에 표시"""
        # canvasx/canvasy: 스크롤된 만큼을 반영한 캔버스 좌표
        col = int((self.canvas.canvasx(event.x) - self.PAD) // self.size)
        row = int((self.canvas.canvasy(event.y) - self.PAD) // self.size)
        idx = row * self.cols + col
        if row >= 0 and 0 <= col < self.cols and idx < len(self.results):
            self.info.config(text=f"{idx + 1}회차 ({row + 1}줄 {col + 1}칸): "
                                  f"{self.results[idx]}")

    def on_wheel(self, event):
        """휠: 위아래 스크롤"""
        up = event.num == 4 or event.delta > 0
        self.canvas.yview_scroll(-3 if up else 3, "units")

    def on_ctrl_wheel(self, event):
        """Ctrl + 휠: 마우스 위치 기준 확대/축소"""
        up = event.num == 4 or event.delta > 0
        self.zoom(1.25 if up else 1 / 1.25, event.x, event.y)


if __name__ == "__main__":
    root = tk.Tk()
    App(root)
    root.mainloop()
