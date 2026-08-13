import requests

from Utils.tree import add_node

API_URL = "https://api.github.com"
HEADERS = {"Accept": "application/vnd.github+json"}


def fetch_user(username: str) -> dict:
    resp = requests.get(f"{API_URL}/users/{username}", headers=HEADERS, timeout=15)
    resp.raise_for_status()
    return resp.json()


def fetch_repos(username: str) -> list:
    resp = requests.get(
        f"{API_URL}/users/{username}/repos",
        headers=HEADERS,
        params={"per_page": 100, "sort": "pushed"},
        timeout=15,
    )
    if resp.status_code != 200:
        return []
    return resp.json()


def run():
    username = input("Введите GitHub username: ").strip()

    if not username:
        print("Username не может быть пустым")
        input("\nНажмите Enter для продолжения...")
        return

    try:
        user = fetch_user(username)
        if user.get("message") and user.get("documentation_url"):
            print(f"Пользователь не найден или API ошибка: {user.get('message')}")
            input("\nНажмите Enter для продолжения...")
            return

        profile = {
            "login": user.get("login"),
            "id": user.get("id"),
            "name": user.get("name"),
            "company": user.get("company"),
            "location": user.get("location"),
            "email": user.get("email"),
            "blog": user.get("blog"),
            "bio": user.get("bio"),
            "twitter": user.get("twitter_username"),
            "followers": user.get("followers"),
            "following": user.get("following"),
            "public_repos": user.get("public_repos"),
            "created_at": user.get("created_at"),
            "updated_at": user.get("updated_at"),
            "profile_url": user.get("html_url"),
            "avatar_url": user.get("avatar_url"),
        }

        repos = fetch_repos(username)
        repo_list = []
        for repo in repos:
            repo_list.append({
                "name": repo.get("name"),
                "description": repo.get("description"),
                "private": repo.get("private"),
                "language": repo.get("language"),
                "stars": repo.get("stargazers_count"),
                "forks": repo.get("forks_count"),
                "watchers": repo.get("watchers_count"),
                "issues": repo.get("open_issues_count"),
                "default_branch": repo.get("default_branch"),
                "created_at": repo.get("created_at"),
                "updated_at": repo.get("updated_at"),
                "pushed_at": repo.get("pushed_at"),
                "repo_url": repo.get("html_url"),
                "clone_url": repo.get("clone_url"),
            })

        from Utils.html_report import save_result_data
        save_result_data(f"Поиск GitHub: {username}", {"profile": profile, "repositories": repo_list})

        print(f"GitHub: {username}")
        add_node("Профиль", profile, is_last=False)
        add_node("Репозитории", repo_list)
    except requests.HTTPError as e:
        if e.response is not None and e.response.status_code == 404:
            print(f"Пользователь '{username}' не найден")
        else:
            print(f"Ошибка GitHub API: {e}")
    except Exception as e:
        print(f"Ошибка: {e}")

    input("\nНажмите Enter для продолжения...")


if __name__ == "__main__":
    run()
