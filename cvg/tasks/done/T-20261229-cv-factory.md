---
id: T-20261229-cv-factory
title: "Bootstrap the cv_acceleration Factory"
titulo: "Integrar o cv_acceleration à Factory principal"
status: done
format_version: 3
profile: standard
effort: L
budget_iterations: 1
agent: any
parent: (none)
depends_on: []
supersedes: (none)
touches_paths:
  - CLAUDE.md
  - .gitignore
creates_paths:
  - .claude/rules/limites.md
  - .cvg/gate.yaml
  - AGENTS.md
  - factory/GUIDELINES.md
  - factory/factory.yaml
  - factory/runs.jsonl
  - cvg/INDEX.md
  - cvg/brain/decisions/.gitkeep
  - cvg/brain/definitions/.gitkeep
  - cvg/brain/notes/.gitkeep
  - cvg/brain/transcripts/.gitkeep
  - cvg/brain/refs/.gitkeep
  - cvg/docs/brd/.gitkeep
  - cvg/docs/tech-spec/.gitkeep
  - cvg/docs/lessons/.gitkeep
  - cvg/docs/no-go/.gitkeep
  - cvg/docs/adrs/.gitkeep
  - cvg/swimlanes/.gitkeep
  - cvg/tasks/done/.gitkeep
  - cvg/tasks/parked/.gitkeep
  - cvg/execution/.gitkeep
  - cvg/loop/.gitkeep
  - cvg/tasks/README.md
  - cvg/receipts/README.md
source_note: "Pedido do dono de 29/12/2026"
created: 2026-12-29T15:45:00Z
tags: []
owner: (none)
priority: P2
severity: feature
due_date: (none)
precondition: (none)
blocked_reason: (none)
security_class: (none)
source_action_item: (none)
tracker_ref: (none)
execution_backend: claude
signed_off: true
evidence_refs: []
tests:
  na: "Configuração e documentação verificadas pelo eval embutido"
signed_off_by: supervisor:Vera
signed_off_at: 2026-12-29T16:05:05Z
signed_off_sig: hmac-sha256-v3:0a854da3:90341211b71f893f299decefd0df85eb7ec50cac30a0fec0193c0caef3cb8ab1
accepted: true
accepted_by: supervisor:Vera
accepted_at: 2026-12-29T16:08:22Z
accepted_tier: 1
accepted_attempt_id: e19c549b-4290-413e-aec5-37f4683de8ab
accepted_authorization_ref: hmac-sha256-v3:0a854da3:90341211b71f893f299decefd0df85eb7ec50cac30a0fec0193c0caef3cb8ab1
acceptance_record_digest: sha256:3ef4f160b1f96a72cb6b8f95f90aa3071b6cfb3efa41f5728129f13a975a10b8
---

# Integrar o cv_acceleration à Factory principal

## Pedido do dono

vamos criar uma nova factory. cv_acceleration

## Behavior

- **B-1** — GIVEN este template público WHEN a instalação termina THEN o projeto tem identidade, cerca do cvg, diretórios do cvg e um medidor vazio, com motor e JUIZ vindos da principal [pedido: "criar uma nova factory"].
- **B-2** — GIVEN alguém abre o projeto WHEN lê CLAUDE.md ou AGENTS.md THEN encontra o guia da Factory e sua origem, com conda dev-env, assinatura, aceite por eval, JUIZ desligado e privacidade [pedido: "criar uma nova factory"].

## Context

O repo já usa cvkit, regras de privacidade, CI e release próprios. O PR de configuração vem antes do primeiro bind pelo procedimento de bootstrap da Factory. O template comum de limites foi autorizado.

## Goal

Um checkout contém a configuração de engenharia do projeto e usa o cvg da principal. O produto e a publicação permanecem intactos.

## Bordas

- entrada: eval_1 confere a identidade e o controle do cvg.
- legado: eval_1 confere que as instruções do produto seguem em CLAUDE.md.
- colisao: n/a — preserve os arquivos existentes e o cvg init só cria os ausentes.
- tempo: n/a — configuração sem calendário.
- falha: eval_1 falha se faltar configuração ou documentação de uso.
- real: eval_1 usa o executável da Factory principal.

## Success Criteria

```bash
# eval_1: checkout configurado, com cvg central e instruções próprias
eval_1() {
  test -s .cvg/gate.yaml &&
  test -s cvg/INDEX.md &&
  test -s cvg/tasks/README.md &&
  test -s cvg/receipts/README.md &&
  test -f factory/runs.jsonl &&
  test ! -s factory/runs.jsonl &&
  test -s factory/factory.yaml &&
  grep -Eq '^id:[[:space:]]+cv-acceleration[[:space:]]*$' factory/factory.yaml &&
  test -s .claude/rules/limites.md &&
  grep -q '^Escopo:' .claude/rules/limites.md &&
  grep -q '^Só deste projeto:' .claude/rules/limites.md &&
  grep -qi 'PUBLIC repository' CLAUDE.md &&
  grep -Fq 'factory/GUIDELINES.md' CLAUDE.md &&
  grep -Fq 'factory/GUIDELINES.md' AGENTS.md &&
  grep -Fq 'CVG_HOME' factory/GUIDELINES.md &&
  grep -Fq 'dev-env' factory/GUIDELINES.md &&
  grep -Fq '/fabrica' factory/GUIDELINES.md &&
  ! grep -Fq 'gh repo clone' factory/GUIDELINES.md &&
  grep -qi 'eval' factory/GUIDELINES.md &&
  grep -Eqi 'juiz desligado|juiz.*desligado' factory/GUIDELINES.md &&
  test ! -e factory/catalog.yaml &&
  python3 -B -c 'from pathlib import Path; import yaml; load = lambda path: yaml.safe_load(path.read_text()); central = Path.home() / "fabrica"; assert load(Path(".cvg/gate.yaml")) == load(central / ".agents/skills/task-to-runtime-contract/templates/gate.yaml"); assert load(Path("factory/factory.yaml"))["id"] == "cv-acceleration"; common = lambda path: [line for line in path.read_text().splitlines() if line.startswith("- MUST ") and "<" not in line]; expected = common(central / "templates/limites.md"); assert common(Path(".claude/rules/limites.md"))[:len(expected)] == expected' &&
  CVG_HOME="$HOME/fabrica/.agents" CVG_TASKSPEC_BIN="$HOME/fabrica/ferramentas/task-spec/3.8.0/bin/taskspec" "$HOME/fabrica/ferramentas/cvg/cvg" version >/dev/null
}
```

## Validation Card

```yaml
success_criteria:
  - id: eval_1
    description: "Checkout configurado, com cvg central e instruções do projeto"
    runnable: bash
    check_type: deterministic
    verifies: [B-1, B-2]
    terminal: true
    expected_duration_sec: 10
retry_policy:
  max_iterations: 1
  circuit_breaker_no_progress: 1
  on_terminal_failure: park_with_context
agent_contract:
  version: 2
  read: [intent, behavior, contract, guardrails]
  produce: [code]
  required_tools: [git, bash]
  timeout_minutes: 12
  sandbox_type: host
  output_artifacts: []
  mcp_dependencies: []
  emit: [pass, fail, retry_with_reason, parked_with_context]
  backend_metadata: {}
```

## Exit Check

```bash
eval_1
```

## Rollback Plan

Reverter o commit de configuração enquanto o PR estiver em revisão.

## Papéis

- supervisor: Vera | agentspec:architect:genai-architect
- worker: Nina | devops-engineer

## Observability Hooks

(none)

## Anti-Patterns

- Copiar motor, JUIZ ou avaliador para o projeto.
- Colocar dados pessoais, segredo ou caminhos de usuário em arquivos públicos.
- Fazer bind, publicar ou criar release no bootstrap.

## Do-Not-Touch

- `cvg/tasks/T-20261229-cv-factory.md`
- `cvg/tasks/_metrics.jsonl`
- `cvg/tasks/_state.yaml`
- `src/`
- `tests/`
- `examples/`
- `profile/`
- `cv/`
- `templates/`
- `rubric/`
- `.github/`

## Open Questions

(none)
