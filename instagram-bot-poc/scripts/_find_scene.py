"""Find the gojo_explains_nanami scene in scene_pool.py."""
with open(r"C:\Users\Ashish\Desktop\instagram-bot-poc-migrate\instagram-bot-poc\src\scene_pool.py", "r") as f:
    lines = f.readlines()

# Find the scene
for i, line in enumerate(lines):
    if "gojo_explains_nanami" in line:
        print(f"Found at line {i+1}: {line.rstrip()}")
        # Print surrounding lines
        for j in range(i, min(i+50, len(lines))):
            print(f"{j+1}: {lines[j].rstrip()}")
        break
