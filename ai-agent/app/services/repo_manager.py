from git import Repo
import os

BASE = "repos"


def clone_repo(url):
    name = url.split("/")[-1].replace(".git", "")
    path = os.path.join(BASE, name)

    if not os.path.exists(BASE):
        os.makedirs(BASE)

    if not os.path.exists(path):
        Repo.clone_from(url, path)

    return path
