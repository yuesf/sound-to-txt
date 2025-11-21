import os
root = r"D:\Python\Python310\lib\site-packages\funasr"
needle = "paraformer"
for dirpath, _, files in os.walk(root):
    for fname in files:
        if not fname.endswith('.py'):
            continue
        path = os.path.join(dirpath, fname)
        try:
            with open(path, 'r', encoding='utf-8') as f:
                for idx, line in enumerate(f, 1):
                    if needle in line:
                        print(f"{path}:{idx}:{line.strip()}")
        except Exception:
            pass
