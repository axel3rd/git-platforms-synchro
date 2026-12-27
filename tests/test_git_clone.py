import os
import tarfile
import pytest
import git
import git_platforms_synchro
from packaging.version import Version
from modules.utils import delete_temporary_repo_git_directory
from pytest_httpserver import HTTPServer
from git import GitCommandError
from tests.test_utils import get_url_root


def is_git_supported_http_retryStatusCodes() -> bool:
    git_version_string = git.Git().version().split()[-1]
    # remove "local" version, like "2.56.1.windows.2", want 2.56.1
    git_version_string = ".".join(git_version_string.split(".")[:3])
    git_version = Version(git_version_string)
    if git_version >= Version("2.98"):
        return True
    return False


def test_cloned_reuse(caplog: pytest.LogCaptureFixture):
    delete_temporary_repo_git_directory()
    with tarfile.open('tests/resources/spring-petclinic.git.tgz', 'r:gz') as tar:  # NOSONAR : Just for test
        tar.extractall(path=git_platforms_synchro.TMP_REPO_GIT_DIRECTORY, filter='tar')
    git_platforms_synchro.git_clone('https://github.com/spring-projects/spring-petclinic.git')

    assert 'Reusing existing cloned repo https://github.com/spring-projects/spring-petclinic.git' in caplog.text


def test_cloned_new(httpserver: HTTPServer, caplog: pytest.LogCaptureFixture):
    delete_temporary_repo_git_directory()

    # for testing http retry directly (git >= 2.98)
    if is_git_supported_http_retryStatusCodes():
        httpserver.expect_oneshot_request('/spring-projects/spring-petclinic.git/info/refs').respond_with_data(status=502)

    httpserver.expect_request(
        '/spring-projects/spring-petclinic.git/info/refs',
        query_string='service=git-upload-pack',
        method='GET').respond_with_data(
        status=542)

    clone_url = get_url_root(httpserver) + '/spring-projects/spring-petclinic.git'

    with pytest.raises(GitCommandError):
        git_platforms_synchro.git_clone(clone_url)

    assert 'Cloning repo ' + clone_url in caplog.text
    assert '"GET /spring-projects/spring-petclinic.git/info/refs?service=git-upload-pack HTTP/1.1" 542 -' in caplog.text
    assert 'The requested URL returned error: 542' in caplog.text


def test_cloned_bad_from_org(httpserver: HTTPServer, caplog: pytest.LogCaptureFixture):
    delete_temporary_repo_git_directory()
    with tarfile.open('tests/resources/spring-petclinic.git.tgz', 'r:gz') as tar:  # NOSONAR : Just for test
        tar.extractall(path=git_platforms_synchro.TMP_REPO_GIT_DIRECTORY, filter='tar')
    httpserver.expect_request(
        '/spring-projects-other/spring-petclinic.git/info/refs',
        query_string='service=git-upload-pack',
        method='GET').respond_with_data(
        status=542)

    clone_url = get_url_root(httpserver) + '/spring-projects-other/spring-petclinic.git'

    with pytest.raises(GitCommandError):
        git_platforms_synchro.git_clone(clone_url)

    assert 'Cloning repo ' + clone_url in caplog.text
    assert '"GET /spring-projects-other/spring-petclinic.git/info/refs?service=git-upload-pack HTTP/1.1" 542 -' in caplog.text
    assert 'The requested URL returned error: 542' in caplog.text


def test_cloned_bad_from_repo(httpserver: HTTPServer, caplog: pytest.LogCaptureFixture):
    delete_temporary_repo_git_directory()
    with tarfile.open('tests/resources/spring-petclinic.git.tgz', 'r:gz') as tar:  # NOSONAR : Just for test
        tar.extractall(path=git_platforms_synchro.TMP_REPO_GIT_DIRECTORY, filter='tar')

    httpserver.expect_request(
        '/spring-projects/spring-petclinic-other.git/info/refs',
        query_string='service=git-upload-pack',
        method='GET').respond_with_data(
        status=542)

    clone_url = get_url_root(httpserver) + '/spring-projects/spring-petclinic-other.git'

    with pytest.raises(GitCommandError):
        git_platforms_synchro.git_clone(clone_url)

    assert 'Cloning repo ' + clone_url in caplog.text
    assert '"GET /spring-projects/spring-petclinic-other.git/info/refs?service=git-upload-pack HTTP/1.1" 542 -' in caplog.text
    assert 'The requested URL returned error: 542' in caplog.text


def test_mirror_reuse(caplog: pytest.LogCaptureFixture):
    delete_temporary_repo_git_directory()
    with tarfile.open('tests/resources/spring-petclinic.git.bare.tgz', 'r:gz') as tar:  # NOSONAR : Just for test
        tar.extractall(path=git_platforms_synchro.TMP_REPO_GIT_DIRECTORY, filter='tar')

    git_platforms_synchro.git_clone(
        'https://github.com/spring-projects/spring-petclinic.git', mirror=True)

    assert 'Reusing existing cloned repo https://github.com/spring-projects/spring-petclinic.git' in caplog.text


def test_mirror_new(httpserver: HTTPServer, caplog: pytest.LogCaptureFixture):
    delete_temporary_repo_git_directory()

    # for testing http retry directly
    if is_git_supported_http_retryStatusCodes():
        httpserver.expect_oneshot_request('/spring-projects/spring-petclinic.git/info/refs').respond_with_data(status=502)

    httpserver.expect_request(
        '/spring-projects/spring-petclinic.git/info/refs',
        query_string='service=git-upload-pack',
        method='GET').respond_with_data(
        status=542)

    url = get_url_root(httpserver)
    with pytest.raises(GitCommandError):
        git_platforms_synchro.git_clone(url + '/spring-projects/spring-petclinic.git', mirror=True)

    assert '"GET /spring-projects/spring-petclinic.git/info/refs?service=git-upload-pack HTTP/1.1" 542 -' in caplog.text
    assert 'The requested URL returned error: 542' in caplog.text


def test_mirror_bad_from_org(httpserver: HTTPServer, caplog: pytest.LogCaptureFixture):
    delete_temporary_repo_git_directory()
    with tarfile.open('tests/resources/spring-petclinic.git.bare.tgz', 'r:gz') as tar:  # NOSONAR : Just for test
        tar.extractall(path=git_platforms_synchro.TMP_REPO_GIT_DIRECTORY, filter='tar')

    httpserver.expect_request(
        '/spring-projects-other/spring-petclinic.git/info/refs',
        query_string='service=git-upload-pack',
        method='GET').respond_with_data(
        status=542)

    clone_url = get_url_root(httpserver) + '/spring-projects-other/spring-petclinic.git'

    with pytest.raises(GitCommandError):
        git_platforms_synchro.git_clone(clone_url, mirror=True)

    assert 'Cloning repo ' + clone_url in caplog.text
    assert '"GET /spring-projects-other/spring-petclinic.git/info/refs?service=git-upload-pack HTTP/1.1" 542 -' in caplog.text
    assert 'The requested URL returned error: 542' in caplog.text


def test_mirror_bad_from_repo(httpserver: HTTPServer, caplog: pytest.LogCaptureFixture):
    delete_temporary_repo_git_directory()
    with tarfile.open('tests/resources/spring-petclinic.git.bare.tgz', 'r:gz') as tar:  # NOSONAR : Just for test
        tar.extractall(path=git_platforms_synchro.TMP_REPO_GIT_DIRECTORY, filter='tar')

    httpserver.expect_request(
        '/spring-projects/spring-petclinic-other.git/info/refs',
        query_string='service=git-upload-pack',
        method='GET').respond_with_data(
        status=542)

    clone_url = get_url_root(httpserver) + '/spring-projects/spring-petclinic-other.git'

    with pytest.raises(GitCommandError):
        git_platforms_synchro.git_clone(clone_url, mirror=True)

    assert 'Cloning repo ' + clone_url in caplog.text
    assert '"GET /spring-projects/spring-petclinic-other.git/info/refs?service=git-upload-pack HTTP/1.1" 542 -' in caplog.text
    assert 'The requested URL returned error: 542' in caplog.text


def test_clone_proxy_disable_ssl(httpserver: HTTPServer, caplog: pytest.LogCaptureFixture):
    delete_temporary_repo_git_directory()

    clone_url = get_url_root(httpserver) + '/spring-projects/spring-petclinic.git'

    with pytest.raises(GitCommandError):
        git_platforms_synchro.git_clone(clone_url, disable_ssl_verify=True, proxy='http://localhost:' + str(httpserver.port + 1))

    assert 'Cloning repo ' + clone_url in caplog.text
    if os.name != 'nt':
        assert 'Failed to connect to localhost port ' in caplog.text
