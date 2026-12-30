# {name}

Website redesign proposal. Unofficial and private.

- Current site: {url}
- Public proposal: {artifact}
- Status: first lines of [brief.md](brief.md)

## Work on it

Clone it into a short path such as the Desktop, because some old file names are very long:

    git clone -c core.longpaths=true https://github.com/ses-k/{repo}.git

Then open this folder in Claude Code. It reads `CLAUDE.md`, which explains the rest.

To look at the redesign, run this and open http://localhost:4180/mock/

    python -m http.server 4180 --bind 127.0.0.1

To check it after a change:

    node tools/check_mock.mjs .
