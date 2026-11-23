import random, string

def generate_keys(count=5):
    keys = []
    for _ in range(count):
        part1 = "".join(random.choices(string.ascii_uppercase + string.digits, k=4))
        part2 = str(sum(ord(c) for c in part1) * 7)
        keys.append(f"PULSE-{part1}-{part2}")
    return keys

if __name__ == "__main__":
    print("=== СГЕНЕРИРОВАННЫЕ PRO-КЛЮЧИ ===")
    for k in generate_keys(5):
        print(k)
