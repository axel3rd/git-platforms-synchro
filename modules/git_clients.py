import sys
import re
import os
import tarfile
from abc import ABC
from git import Repo
from pathlib import Path
from requests import Session
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry
from modules.git_filesystem_config import GitLocalRepoConfigJsonObject
from modules.utils import delete_temporary_repo_git_directory

try:
    from atlassian import Bitbucket
    BITBUCKET_AVAILABLE = True
except ImportError:
    BITBUCKET_AVAILABLE = False
try:
    from gerrit import GerritClient
    from gerrit.utils.exceptions import ProjectNotFoundError
    GERRIT_AVAILABLE = True
except ImportError:
    GERRIT_AVAILABLE = False
try:
    from gitea import Gitea, Organization, User, Repository, NotFoundException
    GITEA_AVAILABLE = True
except ImportError:
    GITEA_AVAILABLE = False
try:
    from gitlab import Gitlab, GitlabError
    import requests
    GITLAB_AVAILABLE = True
except ImportError:
    GITLAB_AVAILABLE = False
try:
    from github import Github, Auth, GithubException
    GITHUB_AVAILABLE = True
except ImportError:
    GITHUB_AVAILABLE = False


MSG_EMPTY_ORG = 'Organization name cannot be empty.'
MSG_EMPTY_REPO = 'Repository name cannot be empty.'
MSG_EMPTY_BRANCH = 'Branch name cannot be empty.'
MSG_GERRIT_ORG = 'Gerrit organization name should be empty.'
MSG_FILE_ORG = 'File organization name should be empty.'
MSG_CREATE_REPO_DESCRIPTION = 'TODO - Provide a description for this repository.'

FILE_TAR_GZ_SUFFIX = '.tar.gz'


def check_input_empty(param: str, message: str):
    if param is not None and len(param) > 0:
        raise ValueError(message)


def check_input(param: str, message: str):
    if param is None or len(param) == 0:
        raise ValueError(message)


def check_inputs(org: str, repo: str = None):
    check_input(org, MSG_EMPTY_ORG)
    check_input(repo, MSG_EMPTY_REPO)


def apply_retry(session: Session):
    retry_strategy = Retry(total=5, backoff_factor=1, status_forcelist=[408, 429, 502, 503, 504, 522, 524])
    adapter = HTTPAdapter(max_retries=retry_strategy)
    session.mount("http://", adapter)
    session.mount("https://", adapter)


def check_git_platform(sys_env: bool, type: str, type_wanted: str, url: str):
    if not sys_env:
        return False
    if type is not None and type.strip() != '':
        return type_wanted.casefold() == type.casefold()
    return type_wanted.casefold() in url.casefold()


class GitClient(ABC):

    def get_login_or_token(self) -> str:
        # Should return the login or token of the platform
        pass

    def get_password(self) -> str:
        # Should return the password of the platform
        pass

    def get_url(self) -> str:
        # Should return the base URL of the platform
        pass

    def get_repos(self, org: str) -> list:
        # Should return a list of repositories names
        pass

    def has_repo(self, org: str, repo: str) -> bool:
        # Should return True if the repository exists, False otherwise
        pass

    def get_branches(self, org: str, repo: str) -> dict:
        # Should return a dictionary with branch names as keys and commit hashes as values
        pass

    def get_tags(self, org: str, repo: str) -> dict:
        # Should return a dictionary with tag names as keys and commit hashes as values
        pass

    def get_repo_description(self, org: str, repo: str) -> str:
        # Should return the description of the repository
        pass

    def get_repo_clone_url(self, org: str, repo: str) -> str:
        # Should return the clone URL of the repository
        pass

    def create_repo(self, org: str, repo: str, description: str = MSG_CREATE_REPO_DESCRIPTION):
        # Should create a repository in the platform
        pass

    def delete_branch(self, org: str, repo: str, branch: str):
        # Should delete the repository branch the platform
        pass

    def do_before_push(self, org: str, repo: str):
        # Operations to do before pushing to the repository (e.g., create repo if not exists)
        pass

    def do_after_push(self, org: str, repo: str):
        # Operations to do after pushing to the repository (e.g., any updates)
        pass

    def do_after_repo_sync(self, org: str, repo: str):
        # Operations to do after synchronizing the repository (e.g., any updates)
        pass


class BitbucketClient(GitClient):

    def __init__(self, url: str, login_or_token: str = None, password: str = None, ssl_verify: bool = True, proxy: str = None):
        self.bitbucket = Bitbucket(url=url, username=login_or_token, password=password, verify_ssl=ssl_verify)
        self.bitbucket._session.proxies = {'http': proxy, 'https': proxy}
        self.login_or_token = login_or_token
        self.password = password
        apply_retry(self.bitbucket._session)

    def get_login_or_token(self) -> str:
        return self.login_or_token

    def get_password(self) -> str:
        return self.password

    def get_url(self) -> str:
        return self.bitbucket.url

    def get_repos(self, org: str) -> list:
        check_input(org, MSG_EMPTY_ORG)
        repos = []
        for repo in self.bitbucket.repo_all_list(org):
            repos.append(repo['slug'])
        return repos

    def has_repo(self, org: str, repo: str) -> bool:
        check_inputs(org, repo)
        return self.bitbucket.repo_exists(org, repo)

    def get_repo_description(self, org: str, repo: str) -> str:
        check_inputs(org, repo)
        return self.bitbucket.get_repo(org, repo)['description']

    def get_repo_clone_url(self, org: str, repo: str) -> str:
        check_inputs(org, repo)
        for link in self.bitbucket.get_repo(org, repo)['links']['clone']:
            if 'http' == link['name']:
                return link['href']
        raise ValueError('Cannot not found http clone link')

    def get_branches(self, org: str, repo: str) -> dict:
        check_inputs(org, repo)
        branches_commits = {}
        for branch in self.bitbucket.get_branches(org, repo, details=False):
            branches_commits[branch['displayId']] = branch['latestCommit']
        return branches_commits

    def get_tags(self, org: str, repo: str) -> dict:
        check_inputs(org, repo)
        tags_commits = {}
        for tag in self.bitbucket.get_tags(org, repo, limit=0):
            tags_commits[tag['displayId']] = tag['latestCommit']
        return tags_commits

    def create_repo(self, org: str, repo: str, description: str = MSG_CREATE_REPO_DESCRIPTION):
        check_inputs(org, repo)
        self.bitbucket.create_repo(org, repo)
        self.bitbucket.update_repo(org, repo, description=description)

    def delete_branch(self, org: str, repo: str, branch: str):
        check_inputs(org, repo)
        check_input(branch, MSG_EMPTY_BRANCH)
        self.bitbucket.delete_branch(org, repo, branch)


class GerritCodeReviewClient(GitClient):

    def __init__(self, url, login_or_token: str = None, password: str = None, ssl_verify: bool = True, proxy: str = None):
        self.url = url
        self.login_or_token = login_or_token
        self.password = password
        session = requests.Session()
        if proxy is not None:
            session.proxies.update({'http': proxy, 'https': proxy})
        apply_retry(session)
        self.gerrit = GerritClient(base_url=url, username=login_or_token, password=password, ssl_verify=ssl_verify, session=session)

    def get_login_or_token(self) -> str:
        return self.login_or_token

    def get_password(self) -> str:
        return self.password

    def get_url(self) -> str:
        return self.url

    def get_repos(self, org: str) -> list:
        check_input_empty(org, MSG_GERRIT_ORG)
        repos = []
        repos.extend(self.gerrit.projects.list(is_all=True))
        return repos

    def has_repo(self, org: str, repo: str) -> bool:
        check_input_empty(org, MSG_GERRIT_ORG)
        check_input(repo, MSG_EMPTY_REPO)
        try:
            return self.gerrit.projects.get(repo) is not None
        except ProjectNotFoundError:
            return False

    def get_repo_description(self, org: str, repo: str) -> str:
        check_input_empty(org, MSG_GERRIT_ORG)
        check_input(repo, MSG_EMPTY_REPO)
        return self.gerrit.projects.get(repo).get_description()

    def get_repo_clone_url(self, org: str, repo: str) -> str:
        check_input_empty(org, MSG_GERRIT_ORG)
        check_input(repo, MSG_EMPTY_REPO)
        return self.url + '/' + repo + '.git'

    def get_branches(self, org: str, repo: str) -> dict:
        check_input_empty(org, MSG_GERRIT_ORG)
        check_input(repo, MSG_EMPTY_REPO)
        branches_commits = {}
        for branch in self.gerrit.projects.get(repo).branches.list(limit=0):
            if branch['ref'] in ('HEAD', 'refs/meta/config'):
                continue
            branches_commits[branch['ref'].removeprefix('refs/heads/')] = branch['revision']
        return branches_commits

    def get_tags(self, org: str, repo: str) -> dict:
        check_input_empty(org, MSG_GERRIT_ORG)
        check_input(repo, MSG_EMPTY_REPO)
        tags_commits = {}
        for tag in self.gerrit.projects.get(repo).tags.list(limit=0):
            # Trick when where is no tag
            if tag in ('[', ']'):
                continue
            tags_commits[tag['ref'].removeprefix('refs/tags/')] = tag['revision']
        return tags_commits

    def create_repo(self, org: str, repo: str, description: str = MSG_CREATE_REPO_DESCRIPTION):
        check_input_empty(org, MSG_GERRIT_ORG)
        check_input(repo, MSG_EMPTY_REPO)
        input_ = {"description": description, "submit_type": "INHERIT"}
        self.gerrit.projects.create(repo, input_)

    def delete_branch(self, org: str, repo: str, branch: str):
        check_input_empty(org, MSG_GERRIT_ORG)
        check_input(repo, MSG_EMPTY_REPO)
        check_input(branch, MSG_EMPTY_BRANCH)
        self.gerrit.projects.get(repo).branches.delete(branch)


class GiteaClient(GitClient):

    def __init__(self, url: str, login_or_token: str = None, password: str = None, ssl_verify: bool = True, proxy: str = None):
        self.gitea = Gitea(gitea_url=url, auth=(
            login_or_token, password), verify=ssl_verify, proxy=proxy)
        self.login_or_token = login_or_token
        self.password = password
        apply_retry(self.gitea.requests)

    def get_login_or_token(self) -> str:
        return self.login_or_token

    def get_password(self) -> str:
        return self.password

    def get_url(self) -> str:
        return self.gitea.url

    def get_repos(self, org: str) -> list:
        check_input(org, MSG_EMPTY_ORG)
        repos = []
        for repo in User.request(self.gitea, org).get_repositories():
            repos.append(repo.name)
        return repos

    def has_repo(self, org: str, repo: str) -> bool:
        check_inputs(org, repo)
        try:
            return Repository.request(self.gitea, org, repo) is not None
        except NotFoundException:
            return False

    def get_repo_description(self, org: str, repo: str) -> str:
        check_inputs(org, repo)
        return Repository.request(self.gitea, org, repo).description

    def get_repo_clone_url(self, org: str, repo: str) -> str:
        check_inputs(org, repo)
        return Repository.request(self.gitea, org, repo).clone_url

    def get_branches(self, org: str, repo: str) -> dict:
        check_inputs(org, repo)
        branches_commits = {}
        if sys.version_info >= (3, 13):
            results = Repository.request(self.gitea, org, repo).get_branches()
            for result in results:
                branches_commits[result.name] = result.commit['id']
        else:
            results = self.gitea.requests_get_paginated('/repos/%s/%s/branches' % (org, repo))
            for result in results:
                branches_commits[result['name']] = result['commit']['id']
        return branches_commits

    def get_tags(self, org: str, repo: str) -> dict:
        check_inputs(org, repo)
        tags_commits = {}
        if sys.version_info >= (3, 13):
            results = Repository.request(self.gitea, org, repo).get_tags()
            for result in results:
                tags_commits[result.name] = result.id
        else:
            results = self.gitea.requests_get_paginated('/repos/%s/%s/tags' % (org, repo))
            for result in results:
                tags_commits[result['name']] = result['id']
        return tags_commits

    def create_repo(self, org: str, repo: str, description: str = MSG_CREATE_REPO_DESCRIPTION):
        check_inputs(org, repo)
        try:
            if sys.version_info >= (3, 13):
                Organization.request(self.gitea, org).create_repo(repo_name=repo, description=description, auto_init=False)
            else:
                Organization.request(self.gitea, org).create_repo(repoName=repo, description=description, autoInit=False)
        except NotFoundException:
            User.request(self.gitea, org).create_repo(repoName=repo, description=description, autoInit=False)

    def delete_branch(self, org: str, repo: str, branch: str):
        check_inputs(org, repo)
        check_input(branch, MSG_EMPTY_BRANCH)
        self.gitea.requests_delete(str(Repository.REPO_BRANCHES + '/%s') % (org, repo, branch))


class GitHubClient(GitClient):

    def __init__(self, url, login_or_token: str = None, password: str = None, ssl_verify: bool = True, proxy: str = None):
        if proxy is not None:
            raise NotImplementedError(
                'Proxy not implemented yet for GitHubClient (PyGithub#2426). Please use HTTP_PROXY/HTTPS_PROXY/NO_PROXY environment variables.')
        self.url = url
        auth = None
        if login_or_token is not None:
            if re.match(r'^gh._\w+$', login_or_token):
                auth = Auth.Token(login_or_token)
            elif password is not None:
                auth = Auth.Login(login_or_token, password)
        self.github = Github(base_url=url, auth=auth, verify=ssl_verify)
        self.login_or_token = login_or_token
        self.password = password

    def get_login_or_token(self) -> str:
        return self.login_or_token

    def get_password(self) -> str:
        return self.password

    def get_url(self) -> str:
        return self.url

    def get_repos(self, org: str) -> list:
        check_input(org, MSG_EMPTY_ORG)
        repos = []
        for repo in self.github.get_user(org).get_repos():
            repos.append(repo.name)
        return repos

    def has_repo(self, org: str, repo: str) -> bool:
        check_inputs(org, repo)
        try:
            return self.github.get_user(org).get_repo(repo) is not None
        except GithubException as e:
            if e.status == 404:
                return False
            raise e

    def get_repo_description(self, org: str, repo: str) -> str:
        check_inputs(org, repo)
        return self.github.get_user(org).get_repo(repo).description

    def get_repo_clone_url(self, org: str, repo: str) -> str:
        check_inputs(org, repo)
        return self.github.get_user(org).get_repo(repo).clone_url

    def get_branches(self, org: str, repo: str) -> dict:
        check_inputs(org, repo)
        branches_commits = {}
        for branch in self.github.get_user(org).get_repo(repo).get_branches():
            branches_commits[branch.name] = branch.commit.sha
        return branches_commits

    def get_tags(self, org: str, repo: str) -> dict:
        check_inputs(org, repo)
        tags_commits = {}
        for tag in self.github.get_user(org).get_repo(repo).get_tags():
            tags_commits[tag.name] = tag.commit.sha
        return tags_commits

    def create_repo(self, org: str, repo: str, description: str = MSG_CREATE_REPO_DESCRIPTION):
        check_inputs(org, repo)
        try:
            self.github.get_organization(org).create_repo(name=repo, description=description, auto_init=False)
        except GithubException as e:
            if e.status == 404:
                # Use github.get_user().create_repo() for that case (get_user(xxx) does not have create_repo())
                self.github.get_user().create_repo(name=repo, description=description, auto_init=False)
            else:
                raise e

    def delete_branch(self, org: str, repo: str, branch: str):
        check_inputs(org, repo)
        check_input(branch, MSG_EMPTY_BRANCH)
        self.github.get_user(org).get_repo(repo).get_git_ref('heads/' + branch).delete()


class GitLabClient(GitClient):

    def __init__(self, url, login_or_token: str = None, password: str = None, ssl_verify: bool = True, proxy: str = None):
        self.url = url
        self.login_or_token = login_or_token
        self.password = password
        session = requests.Session()
        private_token = None
        http_username = None
        http_password = None
        if login_or_token is not None and login_or_token.startswith('glpat-') and len(login_or_token) >= 55:
            private_token = login_or_token
        elif password is not None and password.startswith('glpat-') and len(password) >= 55:
            private_token = password
        elif password is not None:
            http_username = login_or_token
            http_password = password
        if proxy is not None:
            session.proxies.update({'http': proxy, 'https': proxy})
        apply_retry(session)

        self.gitlab = Gitlab(
            self.url,
            http_username=http_username,
            http_password=http_password,
            private_token=private_token,
            ssl_verify=ssl_verify,
            session=session)

    def get_login_or_token(self) -> str:
        return self.login_or_token

    def get_password(self) -> str:
        return self.password

    def get_url(self) -> str:
        return self.url

    def get_repos(self, org: str) -> list:
        check_input(org, MSG_EMPTY_ORG)
        repos = []
        for repo in self.gitlab.users.list(username=org)[0].projects.list(all=True, include_subgroups=True):
            repos.append(repo.name)
        return repos

    def has_repo(self, org: str, repo: str) -> bool:
        check_inputs(org, repo)
        try:
            return self.gitlab.projects.get(str(org + '/' + repo)) is not None
        except GitlabError as e:
            if e.response_code == 404:
                return False
            raise e

    def get_repo_description(self, org: str, repo: str) -> str:
        check_inputs(org, repo)
        return self.gitlab.projects.get(str(org + '/' + repo)).description

    def get_repo_clone_url(self, org: str, repo: str) -> str:
        check_inputs(org, repo)
        return self.gitlab.projects.get(str(org + '/' + repo)).http_url_to_repo

    def get_branches(self, org: str, repo: str) -> dict:
        check_inputs(org, repo)
        branches_commits = {}
        for branch in self.gitlab.projects.get(str(org + '/' + repo)).branches.list(all=True):
            branches_commits[branch.name] = branch.commit['id']
        return branches_commits

    def get_tags(self, org: str, repo: str) -> dict:
        check_inputs(org, repo)
        tags_commits = {}
        for tag in self.gitlab.projects.get(str(org + '/' + repo)).tags.list(all=True):
            tags_commits[tag.name] = tag.commit['id']
        return tags_commits

    def create_repo(self, org: str, repo: str, description: str = MSG_CREATE_REPO_DESCRIPTION):
        check_inputs(org, repo)
        self.gitlab.projects.create({'name': repo, 'description': description, 'visibility': 'private'})

    def delete_branch(self, org: str, repo: str, branch: str):
        check_inputs(org, repo)
        check_input(branch, MSG_EMPTY_BRANCH)
        self.gitlab.projects.get(str(org + '/' + repo)).branches.delete(branch)


class FileClient(GitClient):

    def load_repo_config(self, repo: str) -> GitLocalRepoConfigJsonObject:
        config = GitLocalRepoConfigJsonObject(self.url + '/' + repo + '.json')
        return config

    def __init__(self, url, login_or_token: str = None, password: str = None, ssl_verify: bool = True, proxy: str = None):
        if proxy is not None:
            raise NotImplementedError('Proxy not implemented yet for FileClient.')
        check_input_empty(login_or_token, 'File login (or token) name should be empty.')
        check_input_empty(password, 'File password (or token) name should be empty.')
        self.url = url.removeprefix('file://')

    def get_url(self) -> str:
        return self.url

    def get_repos(self, org: str) -> list:
        check_input_empty(org, MSG_FILE_ORG)
        return [
            f.stem
            for f in Path(self.url).glob("*.json")
            if f.is_file()
        ]

    def has_repo(self, org: str, repo: str) -> bool:
        check_input_empty(org, MSG_FILE_ORG)
        check_input(repo, MSG_EMPTY_REPO)
        if os.path.exists(self.url + '/' + repo + '.json'):
            return True
        return False

    def get_repo_description(self, org: str, repo: str) -> str:
        check_input_empty(org, MSG_FILE_ORG)
        check_input(repo, MSG_EMPTY_REPO)
        config = self.load_repo_config(repo)
        return config.description

    def get_repo_clone_url(self, org: str, repo: str) -> str:
        check_input_empty(org, MSG_FILE_ORG)
        check_input(repo, MSG_EMPTY_REPO)
        return Repo(self.url + '/' + repo).git_dir

    def get_branches(self, org: str, repo: str) -> dict:
        check_input_empty(org, MSG_FILE_ORG)
        check_input(repo, MSG_EMPTY_REPO)
        config = self.load_repo_config(repo)
        return config.branches

    def get_tags(self, org: str, repo: str) -> dict:
        check_input_empty(org, MSG_FILE_ORG)
        check_input(repo, MSG_EMPTY_REPO)
        config = self.load_repo_config(repo)
        return config.tags

    def create_repo(self, org: str, repo: str, description: str = MSG_CREATE_REPO_DESCRIPTION):
        check_input_empty(org, MSG_FILE_ORG)
        check_input(repo, MSG_EMPTY_REPO)
        config = self.load_repo_config(repo)
        config.name = repo
        config.description = description
        config.save()

    def delete_branch(self, org: str, repo: str, branch: str):
        check_input_empty(org, MSG_FILE_ORG)
        check_input(repo, MSG_EMPTY_REPO)
        raise NotImplementedError('Delete branch not implemented for FileClient (Not really any functional meaning).')

    def do_before_push(self, org: str, repo: str):
        check_input_empty(org, MSG_FILE_ORG)
        check_input(repo, MSG_EMPTY_REPO)
        repo_path = self.url + '/' + repo
        if not os.path.exists(repo_path):
            if os.path.exists(repo_path + FILE_TAR_GZ_SUFFIX):
                with tarfile.open(repo_path + FILE_TAR_GZ_SUFFIX, "r:gz") as tar:
                    tar.extractall(path=repo_path, filter='fully_trusted')
            os.makedirs(os.path.dirname(repo_path), exist_ok=True)
            Repo.init(repo_path, bare=True)

    def do_after_push(self, org: str, repo: str):
        check_input_empty(org, MSG_FILE_ORG)
        check_input(repo, MSG_EMPTY_REPO)
        # Updating branches and tags in the JSON file after push
        config = self.load_repo_config(repo)
        git_repo = Repo(self.url + '/' + repo)
        for branch in git_repo.branches:
            config.add_branch(branch.name, branch.commit.hexsha)
        for tag in git_repo.tags:
            config.add_tag(tag.name, tag.commit.hexsha)
        config.save()

    def _reset_owner(self, tarinfo):
        tarinfo.uid = 0
        tarinfo.gid = 0
        tarinfo.uname = ""
        tarinfo.gname = ""
        return tarinfo

    def do_after_repo_sync(self, org: str, repo: str):
        check_input_empty(org, MSG_FILE_ORG)
        check_input(repo, MSG_EMPTY_REPO)
        with tarfile.open(self.url + '/' + repo + FILE_TAR_GZ_SUFFIX, "w:gz") as tar:
            tar.add(self.url + '/' + repo, arcname='.', filter=self._reset_owner)
        delete_temporary_repo_git_directory(path=self.url + '/' + repo, force_if_test_mode=True)


class GitClientFactory:
    @staticmethod
    def create_client(url, type: str = None, login_or_token: str = None, password: str = None,
                      ssl_verify: bool = True, proxy: str = None) -> GitClient:
        if check_git_platform(BITBUCKET_AVAILABLE, type, 'bitbucket', url):
            return BitbucketClient(url, login_or_token, password, ssl_verify, proxy)
        elif check_git_platform(GERRIT_AVAILABLE, type, 'gerrit', url):
            return GerritCodeReviewClient(url, login_or_token, password, ssl_verify, proxy)
        elif check_git_platform(GITEA_AVAILABLE, type, 'gitea', url):
            return GiteaClient(url, login_or_token, password, ssl_verify, proxy)
        elif check_git_platform(GITHUB_AVAILABLE, type, 'github', url):
            return GitHubClient(url, login_or_token, password, ssl_verify, proxy)
        elif check_git_platform(GITLAB_AVAILABLE, type, 'gitlab', url):
            return GitLabClient(url, login_or_token, password, ssl_verify, proxy)
        elif check_git_platform(True, type, 'file', url):
            return FileClient(url, login_or_token, password, ssl_verify, proxy)
        else:
            raise ValueError(
                f'Type "{type}" not supported or not detected from URL "{url}". Or python client dependency not installed - Bitbucket (atlassian-python-api): {BITBUCKET_AVAILABLE}, Gerrit (python-gerrit-api): {GERRIT_AVAILABLE}, Gitea (py-gitea): {GITEA_AVAILABLE}, GitLab (python-gitlab): {GITLAB_AVAILABLE}, GitHub (PyGithub): {GITHUB_AVAILABLE}.')
