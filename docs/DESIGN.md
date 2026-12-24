# Design: StackRangers

The interface is commands, skills, agents and hook messages, plus the site in `website/`.

| Do | Don't |
| --- | --- |
| Short verdict: BLOCKER / WARN / OK | Long essay from a reviewer |
| End a loop by printing the next command for the human | Stop with no next step |
| Prefer a checklist item to a paragraph | Grow every prompt |
| Say what was not verified | Report done without a test run |
| Cover Windows and PowerShell forms of a command | POSIX-only examples |
| Site colors through CSS variables | Inline hex values |
