"""Write data/official.sha256 from the current official files. Run once at step 1, then commit + tag
`baseline-official`. Re-running later is a baseline change and needs human sign-off."""
from s2d import checks

lines = [f"{h}  {p}" for p, h in checks.official_hashes().items()]
checks.BASELINE.write_text("\n".join(lines) + "\n")
print(f"wrote {checks.BASELINE.name}: {len(lines)} files")
