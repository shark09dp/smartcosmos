# Salva o trabalho: commit + push da branch atual (nunca da main) com trava contra segredos e dados locais.
# Uso: .\scripts\salvar.ps1 "feat: descrição curta"
param([string]$Mensagem = "wip: salvamento do dia")
$ErrorActionPreference = "Stop"
Set-Location (Split-Path $PSScriptRoot)

$branch = git branch --show-current
if ($branch -eq "main") { throw "Não commite direto na main. Use develop ou feat/..." }

git add -A
# Repositório PÚBLICO: .env, fotos/armazenamento, backups e modelos de IA de terceiros (CC BY-NC-SA) nunca sobem.
$sensiveis = git diff --cached --name-only | Select-String -Pattern '(^|/)\.env($|\.(?!example))|(^|/)storage/|\.dump$|(^|/)models/|\.onnx$|\.pem$'
if ($sensiveis) {
    git reset | Out-Null
    throw "Arquivo sensível no stage ($($sensiveis -join ', ')). Abortado."
}

git diff --cached --quiet
if ($LASTEXITCODE -eq 0) { "Nada a salvar."; return }

git commit -m $Mensagem
git push -u origin $branch
