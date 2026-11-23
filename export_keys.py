import random, string

def export_batch(count=100, filename="keys_for_shop.txt"):
    unique_keys = set()
    while len(unique_keys) < count:
        part1 = "".join(random.choices(string.ascii_uppercase + string.digits, k=4))
        part2 = str(sum(ord(c) for c in part1) * 7)
        unique_keys.add(f"PULSE-{part1}-{part2}")
    with open(filename, "w") as f:
        f.write(chr(10).join(unique_keys))
    print(f"Сгенерировано {count} уникальных ключей в файл: {filename}")

if __name__ == "__main__":
    export_batch(100)
