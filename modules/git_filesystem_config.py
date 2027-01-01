
import json
from pathlib import Path


class GitLocalRepoConfigJsonObject:
    """Manage a local Git repository configuration stored in JSON."""

    def __init__(self, filename):
        self.filename = Path(filename)

        self._name = ''
        self._description = ''
        self._branches = {}
        self._tags = {}

        self.load()

    # --------------------------------------------------
    # File management
    # --------------------------------------------------

    def load(self):
        """Load configuration from the JSON file."""

        if not self.filename.exists():
            self.save()
            return self

        with self.filename.open('r', encoding='utf-8') as file:
            data = json.load(file)

        self.name = data.get('name', '')
        self.description = data.get('description', '')
        self.branches = data.get('branches', {})
        self.tags = data.get('tags', {})

        return self

    def save(self):
        """Save configuration to the JSON file."""

        self.filename.parent.mkdir(parents=True, exist_ok=True)

        data = {
            'name': self.name,
            'description': self.description,
            'branches': self.branches,
            'tags': self.tags
        }

        with self.filename.open('w', encoding='utf-8') as file:
            json.dump(data, file, indent=4, ensure_ascii=False)

        return self

    # --------------------------------------------------
    # Name
    # --------------------------------------------------

    @property
    def name(self):
        return self._name

    @name.setter
    def name(self, value):
        if not isinstance(value, str):
            raise TypeError('name must be a string')
        self._name = value

    # --------------------------------------------------
    # Description
    # --------------------------------------------------

    @property
    def description(self):
        return self._description

    @description.setter
    def description(self, value):
        if not isinstance(value, str):
            raise TypeError('description must be a string')
        self._description = value

    # --------------------------------------------------
    # Branches: name -> commit
    # --------------------------------------------------

    @property
    def branches(self):
        return self._branches.copy()

    @branches.setter
    def branches(self, value):
        if not isinstance(value, dict):
            raise TypeError('branches must be a dictionary')

        if not all(
            isinstance(k, str) and isinstance(v, str)
            for k, v in value.items()
        ):
            raise TypeError('branches must contain string names and commits')

        self._branches = value.copy()

    def add_branch(self, name, commit):
        """Add or update a branch commit."""
        if not isinstance(name, str) or not isinstance(commit, str):
            raise TypeError('branch name and commit must be strings')

        self._branches[name] = commit
        return self

    def get_branch(self, name, default=None):
        """Get a branch commit."""
        return self._branches.get(name, default)

    def remove_branch(self, name):
        """Remove a branch."""
        self._branches.pop(name, None)
        return self

    def has_branch(self, name):
        """Check whether a branch exists."""
        return name in self._branches

    def clear_branches(self):
        """Remove all branches."""
        self._branches.clear()
        return self

    # --------------------------------------------------
    # Tags: name -> commit
    # --------------------------------------------------

    @property
    def tags(self):
        return self._tags.copy()

    @tags.setter
    def tags(self, value):
        if not isinstance(value, dict):
            raise TypeError('tags must be a dictionary')

        if not all(
            isinstance(k, str) and isinstance(v, str)
            for k, v in value.items()
        ):
            raise TypeError('tags must contain string names and commits')

        self._tags = value.copy()

    def add_tag(self, name, commit):
        """Add or update a tag commit."""
        if not isinstance(name, str) or not isinstance(commit, str):
            raise TypeError('tag name and commit must be strings')

        self._tags[name] = commit
        return self

    def get_tag(self, name, default=None):
        """Get a tag commit."""
        return self._tags.get(name, default)

    def remove_tag(self, name):
        """Remove a tag."""
        self._tags.pop(name, None)
        return self

    def has_tag(self, name):
        """Check whether a tag exists."""
        return name in self._tags

    def clear_tags(self):
        """Remove all tags."""
        self._tags.clear()
        return self

    # --------------------------------------------------
    # General methods
    # --------------------------------------------------

    def clear(self):
        """Reset all configuration values."""
        self._name = ''
        self._description = ''
        self._branches = {}
        self._tags = {}
        return self

    def to_dict(self):
        """Return configuration as a dictionary."""
        return {
            'name': self.name,
            'description': self.description,
            'branches': self.branches,
            'tags': self.tags
        }

    def __repr__(self):
        return (
            f"GitLocalRepoConfigJsonObject("
            f"name={self.name!r}, "
            f"filename={str(self.filename)!r})"
        )

    def __str__(self):
        return json.dumps(
            self.to_dict(),
            indent=4,
            ensure_ascii=False
        )
