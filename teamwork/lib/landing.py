"""The landing: the changes a worker proposes for its base. Each is a record in local git, read by `landing_git`, whose functions this module re-exports by the same names,
and a merged pull request counts as a change merged, read by `landing_github`, for a repository that lands by pull request.

`pulls(state, limit, branch)` is `number`, `headRefName`, `headRefOid`, `mergedAt`; `conflicts(number)`;
`changed_since(stamp)`, whether a change moved since an ISO time. Branch, change, judge and merge stay
agent steps, done as the landing document says."""
import landing_git
import landing_github


def pulls(state="open", limit=None, branch=None):
    """The local changes of STATE, and for a state that holds merged ones the merged pull requests too, newest merge first; an open change is local only."""
    found = landing_git.pulls(state, limit, branch)
    if found is None or state == "open":
        return found
    return sorted([*found, *landing_github.merged(limit, branch)], key=lambda pull: pull["mergedAt"] or "", reverse=True)[:limit]


def merged_heads(branches):
    """The heads of the merged changes: the newest closed ones, and each of BRANCHES by its name too, since the newest alone would forget an old merge of that very branch."""
    found = [pulls("closed"), *(pulls("closed", branch=branch) for branch in branches)]
    return {pull["headRefOid"] for changes in found for pull in changes if pull["mergedAt"]}


def changed_since(stamp):
    return landing_git.changed_since(stamp) or landing_github.changed_since(stamp)


def __getattr__(name):
    return getattr(landing_git, name)
