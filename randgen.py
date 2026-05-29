def cyclic_shift_left(val, shift, bit_size):
    shift %= bit_size
    # 왼쪽으로 밀어낸 것과, 넘쳐서 오른쪽으로 들어올 것을 합침
    return ((val << shift) & ((1 << bit_size) - 1)) | (val >> (bit_size - shift))

def generate_perfect_random():
    try:
        min_val = int(input("최솟값 (min): "))
        max_val = int(input("최댓값 (max): "))
        s = int(input("초기 시드값 (seed): "))
        n_times = int(input("난수 생성 횟수 (n): "))

        M = max_val - min_val + 1
        
        # 시드값(s)의 이진수 길이를 기준으로 띠의 크기(비트 자릿수)를 결정합니다.
        # 예: s가 17(10001)이면 5비트 공간이 됩니다.
        bit_size = max(s.bit_length(), 1)

        print("난수 생성중")
        print("-" * 50)

        for i in range(1, n_times + 1):
            # 1. 사용자가 말한 방식대로 왼쪽 순환 시프트 적용!
            shifted = cyclic_shift_left(s, i, bit_size)
            
            # 2. n(현재 회차 i)이 짝수면 XOR 후 비트 반전
            if i % 2 == 0:
                xor_val = shifted ^ s
                mask = (1 << bit_size) - 1
                s2 = xor_val ^ mask
            else:
                s2 = shifted
            # 4. s = s % M + s2 % M
            if min_val != 0:
                s = (s % max_val) + (s2 % min_val)
            else:
                s = (s % max_val) + (s2 % (M // 2)) # min_val이 0일 때, s2의 범위를 M의 절반으로 제한하여 더 다양하게 변화하도록 조정
            # 5. 최종 결과 범위 안착
            if s < min_val:
                s += min_val # min_val보다 작은 경우, min_val을 더해서 범위 안으로 끌어올립니다
            final_result = (s % max_val)
            # 이진수 변화를 눈으로 볼 수 있게 출력 덧붙임
            print(f"{i}회차: 결과 값 = {final_result}")

        print("-" * 50)

    except ValueError:
        print("숫자만 정확히 입력해 주세요.")

if __name__ == "__main__":
    generate_perfect_random()