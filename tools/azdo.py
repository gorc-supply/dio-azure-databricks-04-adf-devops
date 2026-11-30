"""Configura o Azure DevOps do Desafio 4 pela API REST, com token Microsoft Entra do `az login` (sem PAT).

Uso (a partir da raiz do repo, com tools/.venv/Scripts/python.exe):
  azdo.py projeto              cria o projeto privado dio-data-factory (Git, Basic) e renomeia o repo para adf-almoxarifado
  azdo.py pipeline             cria o pipeline YAML adf-almoxarifado-ci-cd e autoriza a fila Default
  azdo.py policy               main: PR obrigatório com 1 revisor (o autor pode aprovar) + build validation em adf/
  azdo.py sc                   service connection ARM com workload identity federation + credencial federada na
                               managed identity id-dio-dbx-cicd-brs-004 (sem segredo) + autorização do pipeline
  azdo.py run [false]          dispara o pipeline na main (false = só CI)
  azdo.py runs                 últimas execuções do pipeline
  azdo.py esperar <id>         espera a execução terminar e mostra estágios e etapas
  azdo.py pr-criar <branch> "<título>"   abre PR da branch para a main
  azdo.py pr-status <id>       situação do PR e das políticas
  azdo.py pr-aprovar <id>      meu voto "Approved" (a política permite o autor aprovar; ADR-001)
  azdo.py pr-concluir <id>     merge (sem fast-forward) e apaga a branch de origem
  azdo.py desligar             limpeza: pipeline com queueStatus disabled (gatilhos param)
  azdo.py policy-desligar      limpeza: build validation da main desligada (sem factory, o CI de PR não faz sentido)
  azdo.py sc-apagar            limpeza: apaga a service connection
  azdo.py status               resumo

Por que REST e não `az devops`: no Desafio 3 a extensão recebeu TF400813 depois de ligar a organização ao diretório,
e a REST aceitou o mesmo usuário com o token do `az account get-access-token` (ADR-003 do Desafio 3).
Nada sensível é impresso: IDs de assinatura, tenant e service connection ficam só em memória.
"""
from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
import time
import urllib.error
import urllib.request

ORG = os.environ.get("AZDO_ORG_URL", "https://dev.azure.com/gorc-supply")
PROJ = os.environ.get("AZDO_PROJECT", "dio-data-factory")
REPO = os.environ.get("AZDO_REPO", "adf-almoxarifado")
PIPE = "adf-almoxarifado-ci-cd"
YAML = "/pipelines/azure-pipelines-adf.yml"
SC = "sc-arm-dio-dbx-004"
RG, ID_CICD = "rg-dio-dbx-dev-brs-004", "id-dio-dbx-cicd-brs-004"
AZDO_RESOURCE = "499b84ac-1321-427f-aa17-267ca6975798"  # ID público do aplicativo Azure DevOps no Entra


def _az() -> str:
    return shutil.which("az") or shutil.which("az.cmd") or "az"


def sh(*args: str) -> str:
    # o az é Python: sem isto ele escreve no código de página do console (cp1252) e "Diretório" quebra o UTF-8
    env = {**os.environ, "PYTHONIOENCODING": "utf-8"}
    return subprocess.run(args, check=True, capture_output=True, text=True, encoding="utf-8", env=env).stdout.strip()


_TOKEN: str | None = None


def api(method: str, path: str, body: dict | list | None = None, versao: str = "7.1", base: str = ORG) -> dict:
    global _TOKEN
    if _TOKEN is None:
        _TOKEN = sh(_az(), "account", "get-access-token", "--resource", AZDO_RESOURCE, "--query", "accessToken", "-o", "tsv")
    sep = "&" if "?" in path else "?"
    url = f"{base}/{path}{sep}api-version={versao}"
    req = urllib.request.Request(url, method=method, data=json.dumps(body).encode() if body is not None else None,
                                 headers={"Authorization": f"Bearer {_TOKEN}", "Content-Type": "application/json",
                                          "X-TFS-FedAuthRedirect": "Suppress"})
    try:
        with urllib.request.urlopen(req) as r:
            txt = r.read().decode("utf-8-sig")
            return json.loads(txt) if txt else {}
    except urllib.error.HTTPError as e:
        raise SystemExit(f"{method} {path.split('?')[0]} -> HTTP {e.code}: {e.read().decode('utf-8', 'replace')[:300]}") from None


def projeto() -> dict:
    return api("GET", f"_apis/projects/{PROJ}")


def repo() -> dict:
    return api("GET", f"{PROJ}/_apis/git/repositories/{REPO}")


def pipeline_atual() -> dict | None:
    return next((p for p in api("GET", f"{PROJ}/_apis/pipelines")["value"] if p["name"] == PIPE), None)


def sc_atual() -> dict | None:
    v = api("GET", f"{PROJ}/_apis/serviceendpoint/endpoints?endpointNames={SC}", versao="7.1-preview.4")["value"]
    return v[0] if v else None


def eu() -> str:
    return api("GET", "_apis/connectionData", versao="7.1-preview.1")["authenticatedUser"]["id"]


def cmd_projeto() -> None:
    existentes = {p["name"] for p in api("GET", "_apis/projects")["value"]}
    if PROJ not in existentes:
        basic = next(p for p in api("GET", "_apis/process/processes")["value"] if p["name"] == "Basic")
        op = api("POST", "_apis/projects", {
            "name": PROJ, "visibility": "private",
            "description": "DIO · Azure Databricks · Desafio 4: Azure Data Factory integrado ao Azure Repos (Git, branches e CI/CD)",
            "capabilities": {"versioncontrol": {"sourceControlType": "Git"},
                             "processTemplate": {"templateTypeId": basic["id"]}}})
        for _ in range(30):
            st = api("GET", f"_apis/operations/{op['id']}")["status"]
            if st in ("succeeded", "failed", "cancelled"):
                break
            time.sleep(3)
        print(f"projeto {PROJ}: {st}")
    repos = api("GET", f"{PROJ}/_apis/git/repositories")["value"]
    if not any(r["name"] == REPO for r in repos):
        padrao = next(r for r in repos if r["name"] == PROJ)
        api("PATCH", f"{PROJ}/_apis/git/repositories/{padrao['id']}", {"name": REPO})
    p = projeto()
    print(f"projeto {p['name']} ({p['visibility']}), repo {REPO}: {ORG}/{PROJ}/_git/{REPO}")


def cmd_pipeline() -> None:
    p = pipeline_atual()
    if not p:
        p = api("POST", f"{PROJ}/_apis/pipelines", {
            "name": PIPE, "folder": "\\",
            "configuration": {"type": "yaml", "path": YAML, "repository": {"id": repo()["id"], "type": "azureReposGit"}}})
    fila = api("GET", f"{PROJ}/_apis/distributedtask/queues?queueName=Default", versao="7.1-preview.1")["value"][0]
    api("PATCH", f"{PROJ}/_apis/pipelines/pipelinePermissions/queue/{fila['id']}",
        {"pipelines": [{"id": p["id"], "authorized": True}]}, "7.1-preview.1")
    print(f"pipeline {PIPE} (id {p['id']}) autorizado na fila Default")


def _tipo(nome: str) -> str:
    return next(t["id"] for t in api("GET", f"{PROJ}/_apis/policy/types")["value"] if t["displayName"] == nome)


def cmd_policy() -> None:
    rid, p = repo()["id"], pipeline_atual()
    escopo = [{"repositoryId": rid, "refName": "refs/heads/main", "matchKind": "exact"}]
    atuais = api("GET", f"{PROJ}/_apis/policy/configurations")["value"]
    desejadas = {
        "Minimum number of reviewers": {
            "minimumApproverCount": 1, "creatorVoteCounts": True, "allowDownvotes": False,
            "resetOnSourcePush": True, "scope": escopo},
        "Build": {
            "buildDefinitionId": p["id"], "displayName": "CI do ADF (validate + export)", "queueOnSourceUpdateOnly": False,
            "manualQueueOnly": False, "validDuration": 0, "filenamePatterns": ["/adf/*", "/pipelines/*", "/build/*"],
            "scope": escopo},
    }
    for nome, settings in desejadas.items():
        tid = _tipo(nome)
        if not any(c["type"]["id"] == tid for c in atuais):
            api("POST", f"{PROJ}/_apis/policy/configurations",
                {"isEnabled": True, "isBlocking": True, "type": {"id": tid}, "settings": settings})
    cmd_status_politicas(gravar=True)


def cmd_status_politicas(gravar: bool = False) -> None:
    linhas = []
    for c in api("GET", f"{PROJ}/_apis/policy/configurations")["value"]:
        s = c["settings"]
        extra = (f"revisores={s.get('minimumApproverCount')} autor-aprova={s.get('creatorVoteCounts')}"
                 if "minimumApproverCount" in s else f"pipeline='{s.get('displayName')}' caminhos={s.get('filenamePatterns')}")
        linhas.append(f"{c['type']['displayName']}: ativa={c['isEnabled']} bloqueia={c['isBlocking']} "
                      f"branch={s['scope'][0]['refName']} {extra}")
    print("\n".join(linhas))
    if gravar:
        with open("evidencias/02-politica-branch.txt", "w", encoding="utf-8") as f:
            f.write("\n".join(linhas) + "\n")


def cmd_sc() -> None:
    # só os campos necessários: o nome do diretório (com acento) sai em cp1252 pelo az.cmd e quebraria a leitura
    conta = json.loads(sh(_az(), "account", "show", "--query", "{id:id, name:name, tenantId:tenantId}", "-o", "json"))
    ident = json.loads(sh(_az(), "identity", "show", "-g", RG, "-n", ID_CICD, "-o", "json"))
    sc = sc_atual()
    if not sc:
        p = projeto()
        sc = api("POST", "_apis/serviceendpoint/endpoints", {
            "name": SC, "type": "AzureRM", "url": "https://management.azure.com/",
            "description": f"Desafio 4: CD do ADF. Identidade {ID_CICD} (Data Factory Contributor só no {RG}).",
            "data": {"subscriptionId": conta["id"], "subscriptionName": conta["name"], "environment": "AzureCloud",
                     "scopeLevel": "Subscription", "creationMode": "Manual"},
            "authorization": {"scheme": "WorkloadIdentityFederation",
                              "parameters": {"tenantid": conta["tenantId"], "serviceprincipalid": ident["clientId"]}},
            "isShared": False, "isReady": True,
            "serviceEndpointProjectReferences": [{"projectReference": {"id": p["id"], "name": p["name"]}, "name": SC}],
        }, versao="7.1-preview.4")
    par = sc["authorization"]["parameters"]
    issuer, subject = par["workloadIdentityFederationIssuer"], par["workloadIdentityFederationSubject"]
    feitas = json.loads(sh(_az(), "identity", "federated-credential", "list", "-g", RG, "--identity-name", ID_CICD, "-o", "json"))
    if not any(f["subject"] == subject for f in feitas):
        sh(_az(), "identity", "federated-credential", "create", "-g", RG, "--identity-name", ID_CICD,
           "--name", "fic-azure-devops-sc-arm-dio-dbx-004", "--issuer", issuer, "--subject", subject,
           "--audiences", "api://AzureADTokenExchange")
    p = pipeline_atual()
    if p:
        api("PATCH", f"{PROJ}/_apis/pipelines/pipelinePermissions/endpoint/{sc['id']}",
            {"pipelines": [{"id": p["id"], "authorized": True}]}, "7.1-preview.1")
    linha = (f"service connection {SC}: esquema={sc['authorization']['scheme']} emissor={par.get('workloadIdentityFederationIssuerType')} "
             f"pronta={sc.get('isReady')} credencial federada na {ID_CICD}: ok; pipeline autorizado: {bool(p)}")
    with open("evidencias/07-service-connection.txt", "w", encoding="utf-8") as f:
        f.write(linha + "\n")
    print(linha)


def cmd_run(cd: bool) -> None:
    p = pipeline_atual()
    r = api("POST", f"{PROJ}/_apis/pipelines/{p['id']}/runs", {
        "resources": {"repositories": {"self": {"refName": "refs/heads/main"}}},
        "templateParameters": {"implantarPrd": str(cd).lower()}})
    print(f"run {r['id']} {r['state']} -> {r['_links']['web']['href']}")


def cmd_runs() -> None:
    p = pipeline_atual()
    for r in api("GET", f"{PROJ}/_apis/pipelines/{p['id']}/runs")["value"][:10]:
        print(f"run {r['id']} {r['state']} {r.get('result', '')} {r['name']} {r['createdDate'][:19]}")


def cmd_esperar(run_id: str, limite_s: int = 1500) -> None:
    """Espera a execução terminar e imprime estágios e etapas (com a mensagem das que falharam)."""
    fim = time.time() + limite_s
    while time.time() < fim:
        b = api("GET", f"{PROJ}/_apis/build/builds/{run_id}")
        if b["status"] == "completed":
            break
        time.sleep(15)
    print(f"run {run_id}: {b['status']} {b.get('result')} ({b.get('sourceBranch')})")
    tl = api("GET", f"{PROJ}/_apis/build/builds/{run_id}/timeline")
    for r in sorted(tl.get("records", []), key=lambda r: (r.get("startTime") or "", r.get("order") or 0)):
        if r["type"] in ("Stage", "Task") and r.get("result") not in (None, "skipped") or r["type"] == "Stage":
            msg = "; ".join(i["message"][:200] for i in (r.get("issues") or []) if i.get("type") == "error")
            print(f"  {r['type']:5s} {r.get('result') or r.get('state'):10s} {r['name']}" + (f"  !! {msg}" if msg else ""))


def cmd_pr_criar(branch: str, titulo: str) -> None:
    rid = repo()["id"]
    abertos = api("GET", f"{PROJ}/_apis/git/repositories/{rid}/pullrequests"
                  f"?searchCriteria.sourceRefName=refs/heads/{branch}&searchCriteria.status=active")["value"]
    pr = abertos[0] if abertos else api("POST", f"{PROJ}/_apis/git/repositories/{rid}/pullrequests", {
        "sourceRefName": f"refs/heads/{branch}", "targetRefName": "refs/heads/main", "title": titulo,
        "description": "Validado pela política da main (CI do ADF) e aprovado por revisor."})
    print(f"PR {pr['pullRequestId']} {pr['status']}: {pr['title']}")


def cmd_pr_status(pr_id: str) -> None:
    rid = repo()["id"]
    pr = api("GET", f"{PROJ}/_apis/git/repositories/{rid}/pullrequests/{pr_id}")
    art = f"vstfs:///CodeReview/CodeReviewId/{projeto()['id']}/{pr_id}"
    pols = api("GET", f"{PROJ}/_apis/policy/evaluations?artifactId={art}", versao="7.1-preview.1")["value"]
    print(f"PR {pr_id} {pr['status']} merge={pr.get('mergeStatus')} "
          f"políticas={[(p['configuration']['type']['displayName'], p['status']) for p in pols]}")


def cmd_pr_aprovar(pr_id: str) -> None:
    rid, me = repo()["id"], eu()
    api("PUT", f"{PROJ}/_apis/git/repositories/{rid}/pullrequests/{pr_id}/reviewers/{me}", {"vote": 10})
    print(f"PR {pr_id}: voto Approved registrado")


def cmd_pr_concluir(pr_id: str) -> None:
    rid = repo()["id"]
    pr = api("GET", f"{PROJ}/_apis/git/repositories/{rid}/pullrequests/{pr_id}")
    pr = api("PATCH", f"{PROJ}/_apis/git/repositories/{rid}/pullrequests/{pr_id}", {
        "status": "completed", "lastMergeSourceCommit": pr["lastMergeSourceCommit"],
        "completionOptions": {"mergeStrategy": "noFastForward", "deleteSourceBranch": True,
                              "mergeCommitMessage": f"Merged PR {pr_id}: {pr['title']}"}})
    print(f"PR {pr_id} {pr['status']}")


def cmd_desligar() -> None:
    p = pipeline_atual()
    if not p:
        print("pipeline não existe")
        return
    d = api("GET", f"{PROJ}/_apis/build/definitions/{p['id']}")
    d["queueStatus"] = "disabled"
    print("queueStatus:", api("PUT", f"{PROJ}/_apis/build/definitions/{p['id']}", d)["queueStatus"])


def cmd_policy_desligar() -> None:
    for c in api("GET", f"{PROJ}/_apis/policy/configurations")["value"]:
        if c["type"]["displayName"] == "Build" and c["isEnabled"]:
            c["isEnabled"] = False
            api("PUT", f"{PROJ}/_apis/policy/configurations/{c['id']}", c)
            print(f"policy {c['settings'].get('displayName')} desligada")


def cmd_sc_apagar() -> None:
    sc = sc_atual()
    if not sc:
        print("service connection não existe")
        return
    # O Azure DevOps recusa apagar a service connection enquanto a credencial federada existir no Entra.
    try:
        for f in json.loads(sh(_az(), "identity", "federated-credential", "list", "-g", RG, "--identity-name", ID_CICD, "-o", "json")):
            sh(_az(), "identity", "federated-credential", "delete", "-g", RG, "--identity-name", ID_CICD, "-n", f["name"], "--yes")
            print(f"credencial federada {f['name']} apagada")
    except subprocess.CalledProcessError:
        print("identidade já não existe (credencial federada foi junto)")
    for tentativa in range(1, 11):  # a remoção da credencial federada leva alguns segundos para propagar no Entra
        try:
            api("DELETE", f"_apis/serviceendpoint/endpoints/{sc['id']}?projectIds={projeto()['id']}", versao="7.1-preview.4")
            break
        except SystemExit as e:
            if "federated credentials" not in str(e) or tentativa == 10:
                raise
            print(f"Entra ainda propagando a remoção da credencial (tentativa {tentativa})")
            time.sleep(30)
    print(f"service connection {SC} apagada")


def cmd_status() -> None:
    p, sc = pipeline_atual(), sc_atual()
    if p:
        d = api("GET", f"{PROJ}/_apis/build/definitions/{p['id']}")
        print(f"pipeline: {p['name']} id={p['id']} queueStatus={d.get('queueStatus')}")
    print("service connection:", sc and f"{sc['name']} esquema={sc['authorization']['scheme']} pronta={sc.get('isReady')}")
    cmd_status_politicas()
    print("branches:", [b["name"].replace("refs/heads/", "") for b in
                        api("GET", f"{PROJ}/_apis/git/repositories/{repo()['id']}/refs?filter=heads/")["value"]])


if __name__ == "__main__":
    a = sys.argv[1] if len(sys.argv) > 1 else "status"
    {"projeto": cmd_projeto, "pipeline": cmd_pipeline, "policy": cmd_policy, "sc": cmd_sc, "runs": cmd_runs,
     "desligar": cmd_desligar, "policy-desligar": cmd_policy_desligar, "sc-apagar": cmd_sc_apagar, "status": cmd_status,
     "run": lambda: cmd_run(not (len(sys.argv) > 2 and sys.argv[2].lower() == "false")),
     "esperar": lambda: cmd_esperar(sys.argv[2]),
     "pr-criar": lambda: cmd_pr_criar(sys.argv[2], sys.argv[3]),
     "pr-status": lambda: cmd_pr_status(sys.argv[2]),
     "pr-aprovar": lambda: cmd_pr_aprovar(sys.argv[2]),
     "pr-concluir": lambda: cmd_pr_concluir(sys.argv[2])}[a]()
