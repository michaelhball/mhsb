#!/usr/bin/env bash
# Create or repair every Google Cloud resource that the site (agiantbunny.com) runs on. Safe to run again at any time:
# each step checks for the resource first, and each grant is a no-op when the grant exists.
#
# Run as the personal Google account that owns the project. The script reads the account from
# ACCOUNT and passes --account and --project on every command, so the script never changes a
# gcloud configuration and never depends on which configuration is active:
#
#     ACCOUNT=<you>@gmail.com ./scripts/setup_infra.sh
#
# What the script sets up, and who may do what:
#
#   Artifact Registry repo "mhsb"   holds the images. A cleanup policy keeps the newest five.
#   Service account "mhsb-run"      runs the site. Its only grant is read access to one secret.
#   Secret "flask-secret-key"       the Flask SECRET_KEY. Created with a random value when missing.
#   Workload identity pool/provider exchanges a GitHub Actions identity token for Google access. The
#                                   provider accepts a token only from the CI workflow of this
#                                   repository running on the main branch.
#   Service account "gh-deploy"     the identity GitHub Actions deploys as. It may push images to the
#                                   "mhsb" repo, update the "mhsb" Cloud Run service, and attach
#                                   "mhsb-run" to that service. It holds no project-wide role.
#   Cloud Run service "mhsb"        created from a placeholder image when missing, open to the public,
#                                   reachable through its custom domains only (no *.run.app address).
#                                   CI deploys the real image on the next push to main.
#
# The custom domains (agiantbunny.com, agiantbunny.me, mhsb.me and the www name of each) are Cloud Run
# domain mappings plus DNS records at the registrars. DEVELOPMENT.md describes them. This script does not touch them.
set -euo pipefail

ACCOUNT="${ACCOUNT:?set ACCOUNT to the personal Google account that owns the project}"
PROJECT_ID="${PROJECT_ID:-mhsb-prod}"
REGION="${REGION:-europe-west1}"
SERVICE="${SERVICE:-mhsb}"
AR_REPO="${AR_REPO:-mhsb}"
SECRET_NAME="${SECRET_NAME:-flask-secret-key}"
RUNTIME_SA="mhsb-run@${PROJECT_ID}.iam.gserviceaccount.com"
DEPLOY_SA="gh-deploy@${PROJECT_ID}.iam.gserviceaccount.com"
POOL="${POOL:-github}"
PROVIDER="${PROVIDER:-mhsb}"

# GitHub identifies the repository and its owner by numbers that stay the same when either is renamed.
# A name can pass to another account after a rename. The numbers cannot.
#   gh api repos/michaelhball/mhsb --jq '.id, .owner.id'
GITHUB_REPO="${GITHUB_REPO:-michaelhball/mhsb}"
GITHUB_REPO_ID="${GITHUB_REPO_ID:-786358287}"
GITHUB_OWNER_ID="${GITHUB_OWNER_ID:-25441387}"
WORKFLOW_REF="${GITHUB_REPO}/.github/workflows/ci.yml@refs/heads/main"

if [[ "$ACCOUNT" == *merantix.com || "$ACCOUNT" == *vara.ai ]]; then
  echo "ERROR: '$ACCOUNT' is a work account. The site belongs to a personal project." >&2
  exit 1
fi

# Every gcloud call below goes through this function.
g() { gcloud --account="$ACCOUNT" --project="$PROJECT_ID" --quiet "$@"; }

PROJECT_NUMBER="$(g projects describe "$PROJECT_ID" --format='value(projectNumber)')"
echo "Account : $ACCOUNT"
echo "Project : $PROJECT_ID ($PROJECT_NUMBER), region $REGION"
echo

echo "1. Enabling the APIs the site uses"
g services enable run.googleapis.com artifactregistry.googleapis.com secretmanager.googleapis.com \
  iam.googleapis.com iamcredentials.googleapis.com sts.googleapis.com cloudresourcemanager.googleapis.com

echo "2. Artifact Registry repository '$AR_REPO'"
if ! g artifacts repositories describe "$AR_REPO" --location="$REGION" >/dev/null 2>&1; then
  g artifacts repositories create "$AR_REPO" --location="$REGION" --repository-format=docker \
    --description="Container images for the mhsb.me site"
fi
policy_file="$(mktemp)"
trap 'rm -f "$policy_file"' EXIT
cat >"$policy_file" <<'JSON'
[
  {"name": "keep-newest-five", "action": {"type": "Keep"}, "mostRecentVersions": {"keepCount": 5}},
  {"name": "delete-the-rest", "action": {"type": "Delete"}, "condition": {"tagState": "any"}}
]
JSON
g artifacts repositories set-cleanup-policies "$AR_REPO" --location="$REGION" --policy="$policy_file" --no-dry-run >/dev/null

echo "3. Runtime service account '$RUNTIME_SA'"
if ! g iam service-accounts describe "$RUNTIME_SA" >/dev/null 2>&1; then
  g iam service-accounts create "${RUNTIME_SA%%@*}" --display-name="mhsb.me site runtime"
fi

echo "4. Secret '$SECRET_NAME', readable by the runtime service account"
if ! g secrets describe "$SECRET_NAME" >/dev/null 2>&1; then
  python3 -c "import secrets; print(secrets.token_hex(32), end='')" \
    | g secrets create "$SECRET_NAME" --replication-policy=automatic --data-file=-
fi
g secrets add-iam-policy-binding "$SECRET_NAME" --member="serviceAccount:${RUNTIME_SA}" \
  --role="roles/secretmanager.secretAccessor" --condition=None >/dev/null

echo "5. Workload identity pool '$POOL' and provider '$PROVIDER'"
if ! g iam workload-identity-pools describe "$POOL" --location=global >/dev/null 2>&1; then
  g iam workload-identity-pools create "$POOL" --location=global --display-name="GitHub Actions Pool"
fi
# The provider rejects every token that fails this condition, before any service account is involved.
CONDITION="assertion.repository_id == '${GITHUB_REPO_ID}' && assertion.repository_owner_id == '${GITHUB_OWNER_ID}' && assertion.ref == 'refs/heads/main' && assertion.workflow_ref == '${WORKFLOW_REF}'"
MAPPING="google.subject=assertion.sub,attribute.repository=assertion.repository,attribute.repository_id=assertion.repository_id,attribute.ref=assertion.ref,attribute.workflow_ref=assertion.workflow_ref,attribute.actor=assertion.actor"
if g iam workload-identity-pools providers describe "$PROVIDER" --location=global \
  --workload-identity-pool="$POOL" >/dev/null 2>&1; then
  g iam workload-identity-pools providers update-oidc "$PROVIDER" --location=global \
    --workload-identity-pool="$POOL" --attribute-mapping="$MAPPING" --attribute-condition="$CONDITION" >/dev/null
else
  g iam workload-identity-pools providers create-oidc "$PROVIDER" --location=global \
    --workload-identity-pool="$POOL" --display-name="GitHub mhsb provider" \
    --issuer-uri="https://token.actions.githubusercontent.com" \
    --attribute-mapping="$MAPPING" --attribute-condition="$CONDITION"
fi

echo "6. Deploy service account '$DEPLOY_SA'"
if ! g iam service-accounts describe "$DEPLOY_SA" >/dev/null 2>&1; then
  g iam service-accounts create "${DEPLOY_SA%%@*}" --display-name="GitHub Actions deploy SA (mhsb)"
  sleep 10 # a new service account takes a few seconds to become visible to IAM
fi
# GitHub Actions runs of this repository may act as the deploy service account.
g iam service-accounts add-iam-policy-binding "$DEPLOY_SA" --role="roles/iam.workloadIdentityUser" --condition=None \
  --member="principalSet://iam.googleapis.com/projects/${PROJECT_NUMBER}/locations/global/workloadIdentityPools/${POOL}/attribute.repository_id/${GITHUB_REPO_ID}" >/dev/null
# The deploy service account may push images to this one repository.
g artifacts repositories add-iam-policy-binding "$AR_REPO" --location="$REGION" \
  --member="serviceAccount:${DEPLOY_SA}" --role="roles/artifactregistry.writer" --condition=None >/dev/null
# The deploy service account may attach the runtime service account to a Cloud Run revision.
g iam service-accounts add-iam-policy-binding "$RUNTIME_SA" --member="serviceAccount:${DEPLOY_SA}" \
  --role="roles/iam.serviceAccountUser" --condition=None >/dev/null

echo "7. Cloud Run service '$SERVICE'"
if ! g run services describe "$SERVICE" --region="$REGION" >/dev/null 2>&1; then
  g run deploy "$SERVICE" --region="$REGION" --image=us-docker.pkg.dev/cloudrun/container/hello \
    --service-account="$RUNTIME_SA" --port=8080 --min-instances=0 --max-instances=2
fi
# The service answers on its custom domains only. Its *.run.app address returns 404.
g run services update "$SERVICE" --region="$REGION" --no-default-url >/dev/null
# Anyone may open the site.
g run services add-iam-policy-binding "$SERVICE" --region="$REGION" --member=allUsers \
  --role="roles/run.invoker" --condition=None >/dev/null
# The deploy service account may update this one service.
g run services add-iam-policy-binding "$SERVICE" --region="$REGION" --member="serviceAccount:${DEPLOY_SA}" \
  --role="roles/run.developer" --condition=None >/dev/null

WIF_PROVIDER="$(g iam workload-identity-pools providers describe "$PROVIDER" --location=global \
  --workload-identity-pool="$POOL" --format='value(name)')"
echo
echo "Done. The GitHub repository needs these two Actions variables (Settings > Secrets and variables > Actions > Variables):"
echo "  gh variable set WIF_PROVIDER -R ${GITHUB_REPO} -b '${WIF_PROVIDER}'"
echo "  gh variable set DEPLOY_SA    -R ${GITHUB_REPO} -b '${DEPLOY_SA}'"
