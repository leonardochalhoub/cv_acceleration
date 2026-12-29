# Guia da Factory: cv-acceleration

Guia deste checkout, para pessoas e agentes. Produto, dados e regras de escrita: `CLAUDE.md`. Limites de escopo: `.claude/rules/limites.md`.

## Identidade

- id: `cv-acceleration` (em `factory/factory.yaml`).
- Central da Factory (fonte das ferramentas e da política): repositório privado, disponível localmente em `$HOME/fabrica`. Motor, JUIZ e avaliador ficam lá e não são copiados para cá.
- Este repositório é o `cv_acceleration`, público. O origin dele não é a central.
- Ambiente, a partir da central na main atualizada:

```bash
conda activate dev-env
export CVG_HOME="$HOME/fabrica/.agents"
export CVG_TASKSPEC_BIN="$HOME/fabrica/ferramentas/task-spec/3.8.0/bin/taskspec"
export PATH="$HOME/fabrica/ferramentas/cvg:$HOME/fabrica/ferramentas/task-spec/3.8.0/bin:$PATH"
```

Executável do cvg: `"$HOME/fabrica/ferramentas/cvg/cvg"`.

## Bootstrap

Quem ainda não tem a central em `$HOME/fabrica` e não tem acesso a ela deve pedir ao responsável pela Factory como obtê-la. Com a central já presente, atualize-a antes:

```bash
conda activate dev-env
git -C "$HOME/fabrica" switch main && git -C "$HOME/fabrica" pull --ff-only
```

Neste checkout:

1. `"$HOME/fabrica/ferramentas/cvg/cvg" init` prepara `.cvg/gate.yaml` (cópia do gate central) e `cvg/` (índice, tarefas, recibos e diretórios de trabalho). Só cria o que falta e não sobrescreve arquivo existente.
2. Em um passo separado, o PR de bootstrap entrega o medidor `factory/runs.jsonl` inicialmente vazio. O `cvg init` não cria o medidor e não é crédito dele. Se `factory/runs.jsonl` já existir com registros, preserve-o: não o trunque nem o sobrescreva.
3. O bootstrap não faz bind, publicação nem release. O primeiro bind vem depois do PR de configuração.

## Ambiente Python

Na engenharia desta Factory, todo Python e pip roda no ambiente conda `dev-env`: rode `conda activate dev-env` antes. Nunca use o `base` nem o Python do sistema, e não crie outro ambiente sem pedido. O ambiente `cvkit` do `scripts/setup.sh`, citado no `CLAUDE.md`, é do setup normal do produto, para usuários; não é o ambiente desta engenharia.

## Fluxo normal, depois do bootstrap

As skills `/factory` (triagem, estimativa e condução) e `/factory-licoes` (lições e atualização das skills) são o fluxo vigente. A sequência detalhada e os comandos exatos ficam na skill `/factory`; este resumo não a substitui.

1. Triagem e estimativa da tarefa pela skill `/factory`.
2. Spec assinada pelo supervisor antes de escrever qualquer código. Não edite spec assinada nem os metadados da tarefa.
3. `folha.py preflight` antes do primeiro passo.
4. `ciclo_preflight.py --bind`, depois `cvg bind --task` para ligar a tarefa ao ciclo.
5. Loop com especialista: o worker escreve só nos caminhos liberados pela spec (`touches_paths` e `creates_paths`) e respeita `do_not_touch`.
6. Aceite por folha: `folha.py aceite <spec> --base <commit-assinado>`, depois `folha.py fim <spec> --aceita`. O eval da spec tem de passar.
7. JUIZ desligado neste projeto: nenhum juiz automático é chamado aqui.
8. Commit e bind seguem a spec assinada. Release e publicação só com pedido do dono. Em risco (banco, login, dinheiro, credencial, apagar dado), espere o ok na spec e no pull request.

`taskspec accept` direto não faz parte do fluxo normal: foi exceção do bootstrap, antes do bind.

## Privacidade

- Esta Factory pode estar em repositório público. Nenhum dado pessoal real, segredo, token, contato ou caminho de usuário entra em arquivo, commit ou saída.
- Antes de gravar dado real em `profile/` ou `cv/`, confira `gh repo view --json visibility`. Dado real só entra em repositório privado e depois do ok do dono (`/cv-release`).
- Credenciais: `.env*` e chaves ficam fora do git, sem exceção no `.gitignore`.
- `cvg/tasks/_metrics.jsonl` fica fora do git, pois tem identificadores de operadores. Não o cole em lugar nenhum.
- Artefatos locais do plugin (`.claude/sdd/`, esqueleto de agentes) também ficam fora da entrega.
