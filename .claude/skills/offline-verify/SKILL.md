---
name: offline-verify
description: System-level offline acceptance — block outbound network (pf or LuLu) while keeping localhost, run the full pipeline and UI, record evidence.
---

Scheduled for hours 17–21.
Changing firewall rules is a system setting: give the human the commands; the human applies and removes them.

1. Human enables blocking, keeping loopback. pf example (`/etc/pf.anchors/s2d`):
   `block drop out quick inet from any to ! 127.0.0.0/8` and `block drop out quick inet6 from any to ! ::1`,
   loaded with `sudo pfctl -a s2d -f /etc/pf.anchors/s2d && sudo pfctl -e`. Or LuLu: block all, allow loopback.
2. Evidence that the network is off: `curl -m 5 https://example.com` fails; `curl 127.0.0.1:8080/health` works.
3. Run llama-server, `make smoke`, a small `python -m pipeline.run --limit 20` on test inputs, and launch the
   Streamlit app and load a page. All must complete.
4. Record into `docs/agent/offline_verify_<date>.md`: firewall rules used, commands, outputs, timestamps,
   commit, model sha256. Screenshot of the UI if possible.
5. Human removes the block (`sudo pfctl -a s2d -F all`, or LuLu off).
