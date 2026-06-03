# Hermes Context Import

Imported on 2026-05-27 from the Windows-side source that Hermes originally copied into WSL.

## Source

- Memory: `C:\Users\wayne.huang\.claude\projects\d--Claude-Code\memory`
- Skills: `C:\Users\wayne.huang\.claude\skills`
- Plugin skill: `C:\Users\wayne.huang\.claude\plugins\cache\karpathy-skills\andrej-karpathy-skills\1.0.0\skills\karpathy-guidelines`

The live WSL Hermes context at `~/hermes_context` could not be read in this session because `wsl -d Ubuntu` returned `E_ACCESSDENIED`. The source paths above are the same Windows-side paths used by `D:\Claude_Code\Hermes\setup_context_for_hermes.sh`.

## Contents

- `memory/`: original Hermes/Claude memory markdown files, copied byte-for-byte.
- `skills/`: original custom skills plus `karpathy-guidelines`.

## Codex Status

Current Codex custom skills are available through `C:\Users\wayne.huang\.agents\skills`:

- `as400-connection`
- `cmoney-adox`
- `finlab`
- `karpathy-guidelines`
- `markitdown`
- `mssql-connection`
- `trading-indicators`

`karpathy-guidelines` was copied into `.agents\skills` during this import. It may require a fresh Codex session before it appears in the active skill list.

Codex long-term memory was not overwritten from this import. Treat `memory/` here as the canonical raw Hermes memory bundle for this repo, and consult it directly when Hermes-specific historical context is needed.
