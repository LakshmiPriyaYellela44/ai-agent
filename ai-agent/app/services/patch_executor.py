import subprocess


def apply_patch(path, patch):
    subprocess.run(["git", "apply"], input=patch, text=True, cwd=path)
