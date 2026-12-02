import os

import git

from config import BACKUP_FOLDER

RETRY_EXIT_CODE = 75


class RemoteMainAdvanced(RuntimeError):
    """The generated work must be regenerated from the current main."""


def ci_production_mode():
    return os.getenv("GITHUB_ACTIONS") == "true"


def remote_main_sha(repo):
    """Read the remote branch without updating or rewriting it."""
    result = repo.git.ls_remote("--exit-code", "origin", "refs/heads/main").strip().split()
    if len(result) != 2 or result[1] != "refs/heads/main":
        raise RuntimeError("Nao foi possivel verificar a revisao remota da main.")
    return result[0]


def ensure_current_main(repo=None):
    if not ci_production_mode():
        return
    repo = repo or check_git_repo()
    if repo.head.is_detached or repo.active_branch.name != "main":
        raise RuntimeError("Publicacao financeira em CI exige checkout da main.")
    if remote_main_sha(repo) != repo.head.commit.hexsha:
        raise RemoteMainAdvanced("main avancou durante a geracao; regeneracao necessaria.")



def check_git_repo():
    try:
        repo = git.Repo(search_parent_directories=True)
        return repo
    except git.exc.InvalidGitRepositoryError:
        return git.Repo.init(".")


def get_generated_paths():
    paths = []

    for folder in [BACKUP_FOLDER, "data"]:
        if os.path.isdir(folder):
            paths.append(folder)

    for file_name in ["index.html", "dashboard.html", "report-viewer.html"]:
        if os.path.exists(file_name):
            paths.append(file_name)

    for file_name in os.listdir("."):
        if file_name.endswith(".html") and file_name not in {"index.html", "dashboard.html", "report-viewer.html"}:
            paths.append(file_name)

    return paths


def has_generated_changes():
    """Stage generated files to compare their exact bytes with the last commit."""
    repo = check_git_repo()
    paths = get_generated_paths()
    if not paths:
        return False
    repo.git.add(*paths)
    return bool(repo.git.diff("--cached", "--name-only").strip())


def commit_changes():
    repo = check_git_repo()
    with repo.config_writer() as cfg:
        cfg.set_value("user", "name", "github-actions[bot]")
        cfg.set_value("user", "email", "github-actions[bot]@users.noreply.github.com")

    generated_paths = get_generated_paths()
    if not generated_paths:
        print("Nenhum arquivo gerado encontrado para commitar.")
        return

    repo.git.add(*generated_paths)
    if ci_production_mode():
        ensure_current_main(repo)
    if not repo.git.diff("--cached", "--name-only").strip():
        print("Nenhuma alteração para commitar.")
        return

    base_sha = repo.head.commit.hexsha
    repo.git.commit(m="Atualizando e-mails processados.")
    if not ci_production_mode():
        repo.git.push()
        return
    # Never force-push, and never rebase generated data from an old revision.
    # A lost response after a successful push is verified against origin.
    new_sha = repo.head.commit.hexsha
    try:
        repo.git.push("origin", "HEAD:refs/heads/main")
    except git.exc.GitCommandError as error:
        actual = remote_main_sha(repo)
        if actual == new_sha:
            print("Publicacao confirmada na main apos resposta de push inconclusiva.")
            return
        if actual != base_sha:
            raise RemoteMainAdvanced("main avancou durante o envio; regeneracao necessaria.") from error
        raise
