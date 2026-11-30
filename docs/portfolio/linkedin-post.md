# Rascunho: post de conclusão da série no LinkedIn

> Publicar depois de conferir os quatro READMEs no GitHub. Trocar `[CUSTO DA SÉRIE]` pela soma real do Cost Management (desafios 1 a 4) ou apagar a frase. Imagem sugerida: `images/12-pull-request.png` ou `images/14-pipeline-ci-cd.png`.

---

Terminei a série de Azure Databricks da DIO. Quatro projetos, uma conta de avaliação gratuita e uma regra que eu não quebrei nenhuma vez: tudo que eu criava no Azure era apagado no mesmo dia.

O fio foi um ERP fictício de almoxarifado, que é de onde eu venho. No primeiro desafio montei o Data Factory pensando em custo antes de pensar em pipeline: nomes, tags, orçamento e limpeza. No segundo, os dados saíram de um SQL Server no meu PC para um Data Lake em camadas. No terceiro, viraram análise de MRP em notebooks no Databricks, com PR e CI. No quarto, fechei o ciclo: o Data Factory saiu do "publica direto em produção" e passou a mudar só por pull request, com uma esteira que valida, gera o template e implanta num factory de produção que ninguém edita à mão.

O que eu levo:

Custo é requisito, não relatório de fim de mês. Budget, tag e data de expiração vieram antes do primeiro recurso.

Git em engenharia de dados é controle de revisão de engenharia. O PR é a aprovação da alteração, o diff é o "de/para" e a produção só recebendo da esteira é a liberação de lote.

Identidade dá mais trabalho que código. Nenhum token pessoal na série inteira; e aprendi do jeito difícil que commit feito pela interface leva o e-mail da conta junto.

[CUSTO DA SÉRIE] de crédito nos quatro projetos.

https://github.com/gorc-supply/dio-azure-databricks-04-adf-devops

#Azure #DataFactory #Databricks #AzureDevOps #EngenhariaDeDados #SupplyChain #DIO
