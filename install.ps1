# Install the 3D craft skills: .\install.ps1 [-Target all|agents|claude|codex|opencode|pi]
param([ValidateSet('all', 'agents', 'claude', 'codex', 'opencode', 'pi')][string]$Target = 'all')
& {
    $ErrorActionPreference = 'Stop'
    $ProgressPreference = 'SilentlyContinue'
    $roots = switch ($Target) {
        'all' { '.agents', '.claude' }
        'claude' { '.claude' }
        default { '.agents' } # Codex, OpenCode, Pi and Antigravity all read ~/.agents/skills
    }

    $tmp = $null
    $src = if ($PSScriptRoot) { Join-Path $PSScriptRoot 'skills' }
    if (-not $src -or -not (Test-Path $src)) { # piped from irm
        $tmp = Join-Path ([IO.Path]::GetTempPath()) ([guid]::NewGuid())
        New-Item -ItemType Directory $tmp | Out-Null
        Invoke-WebRequest https://github.com/giBiLatoR/3d-craft-skills/archive/refs/heads/main.zip -OutFile "$tmp/repo.zip" -UseBasicParsing
        Expand-Archive "$tmp/repo.zip" $tmp
        $src = Join-Path $tmp '3d-craft-skills-main/skills'
    }

    foreach ($root in $roots) {
        $dest = Join-Path $HOME "$root/skills"
        New-Item -ItemType Directory -Force $dest | Out-Null
        Copy-Item (Join-Path $src '*') $dest -Recurse -Force
        foreach ($skill in 'threejs-craft', 'sculta-craft', 'blender-craft') { # point commands at this install
            $text = [IO.File]::ReadAllText((Join-Path $src "$skill/SKILL.md"))
            [IO.File]::WriteAllText((Join-Path $dest "$skill/SKILL.md"), $text.Replace('$HOME/.agents/skills', "`$HOME/$root/skills"))
        }
        Write-Host "Installed threejs-craft, sculta-craft and blender-craft in $dest"
    }
    if ($tmp) { Remove-Item $tmp -Recurse -Force }
}
