# Estratégia de branches

O repositório `adf-almoxarifado` (Azure Repos, projeto `dio-data-factory`) tem três tipos de branch. O ADF Studio enxerga todas, mas só uma delas representa "o que foi aprovado".

| Branch | Papel | Quem escreve | Protegida? |
|---|---|---|---|
| `main` | **collaboration branch** do factory `dev`. É a fonte da verdade dos artefatos (`adf/`) e a origem do CI/CD. | só PR | sim: PR obrigatório, 1 aprovação, CI do ADF verde |
| `feature/<descricao>` | trabalho no ADF Studio. Cada "Salvar" no Studio vira um commit aqui. | ADF Studio (eu) | não |
| `import/<descricao>` | branch de importação usada uma vez, quando o factory legado foi ligado ao Git (a `main` já recusava push direto) | ADF Studio | não |
| `adf_publish` | branch que o botão **Publicar** do Studio gera no modo antigo, com o ARM do factory. **Não existe neste projeto**: a publicação é automatizada pela esteira e o botão Publicar foi desabilitado. | ninguém | — |

## Fluxo

```
feature/ajuste-bronze ──(Salvar no Studio = commit)──► PR ──(CI: validate + export, 1 aprovação)──► main
                                                                                                       │
                                                                     CD: ARM exportado → adf-...-prd ◄─┘
```

1. No Studio, crio a branch a partir da `main` (`+ Nova branch`).
2. Altero e **salvo**. Não existe "rascunho" fora do Git: salvar é commitar na branch atual.
3. "Criar solicitação de pull" abre o PR no Azure Repos. A política da `main` roda o CI do ADF e exige uma aprovação.
4. O merge na `main` dispara o pipeline: CI de novo (agora na `main`) e CD para o `prd`.
5. A branch de feature é apagada no merge.

## Política da `main`

| Regra | Valor | Por quê |
|---|---|---|
| Push direto | bloqueado (consequência de qualquer política de branch) | a `main` só muda por PR |
| Revisores mínimos | 1, **o autor pode aprovar o próprio PR** | sou o único membro do projeto; sem isso nenhum PR passaria. Em equipe, desligar e exigir outra pessoa (ADR-001) |
| Voto zerado a cada push novo | sim | aprovação vale para o código que foi revisado, não para o que veio depois |
| Validação de build | pipeline `adf-almoxarifado-ci-cd`, bloqueante, só quando o PR mexe em `/adf/*`, `/pipelines/*` ou `/build/*` | PR só de documentação não precisa validar o factory |

## `adf_publish` × publicação automatizada

No modo antigo, depois do merge alguém abria o Studio na `main` e clicava em **Publicar**: o Studio validava tudo, publicava no factory `dev` e gravava o ARM na `adf_publish`, de onde um release levava para os outros ambientes. O passo manual e o fato de a `adf_publish` ser gerada por uma pessoa clicando eram o ponto fraco.

Na publicação automatizada (a deste projeto), o mesmo "validar tudo + exportar ARM" roda no CI com o pacote npm `@microsoft/azure-data-factory-utilities`, a partir da `main`. Não existe `adf_publish`, e o botão Publicar do Studio fica desabilitado para ninguém sobrescrever o que a esteira implantou.
