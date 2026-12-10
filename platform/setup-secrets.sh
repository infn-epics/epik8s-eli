#!/usr/bin/env bash
# Makes, once, the Secrets the ELI auth, ai-platform and ARGUS Knowledge Hub deployments read (never in git).
# Random values are generated here; the two INFN AI gateway keys are asked for (not echoed). Nothing is printed.
# A Secret that already exists is left alone: running this again never changes a password a database already uses.
#
#   bash platform/setup-secrets.sh            # uses ~/kubeconfigs/kubeeli/config2
#   KUBECONFIG_ELI=/path/to/config bash platform/setup-secrets.sh
set -euo pipefail

KCFG="${KUBECONFIG_ELI:-$HOME/kubeconfigs/kubeeli/config2}"
k() { kubectl --kubeconfig "$KCFG" "$@"; }
rnd() { openssl rand -hex "$1"; }

exists() { k -n "$1" get secret "$2" >/dev/null 2>&1; }
ensure_ns() {
  k get ns "$1" >/dev/null 2>&1 || k create ns "$1"
  # Argo CD's charts declare these namespaces too: let it adopt them.
  k label ns "$1" app.kubernetes.io/part-of=epik8s-platform --overwrite >/dev/null
}

for ns in keycloak ai-platform argus-hub; do ensure_ns "$ns"; done

# One value shared by Keycloak's realm import (client argus-librechat) and LibreChat.
LIBRECHAT_CLIENT_SECRET=""
if exists keycloak keycloak-realm-import; then
  LIBRECHAT_CLIENT_SECRET=$(k -n keycloak get secret keycloak-realm-import -o jsonpath='{.data.LIBRECHAT_CLIENT_SECRET}' | base64 -d)
else
  LIBRECHAT_CLIENT_SECRET=$(rnd 32)
fi

# --- keycloak ---------------------------------------------------------------------------------------------------
if ! exists keycloak keycloak-admin; then
  k -n keycloak create secret generic keycloak-admin \
    --from-literal=username=admin --from-literal=password="$(rnd 18)"
  echo "created keycloak/keycloak-admin"
fi
if ! exists keycloak keycloak-db; then
  k -n keycloak create secret generic keycloak-db --from-literal=password="$(rnd 24)"
  echo "created keycloak/keycloak-db"
fi
if ! exists keycloak keycloak-realm-import; then
  k -n keycloak create secret generic keycloak-realm-import \
    --from-literal=LIBRECHAT_CLIENT_SECRET="$LIBRECHAT_CLIENT_SECRET"
  echo "created keycloak/keycloak-realm-import"
fi

# --- ai-platform: LibreChat -------------------------------------------------------------------------------------
if ! exists ai-platform argus-librechat-credentials; then
  read -r -s -p "INFN AI gateway .90 API key (AIGW_90_API_KEY): " AIGW_90; echo
  read -r -s -p "INFN AI gateway .68 API key (AIGW_WP6_API_KEY, empty to skip): " AIGW_WP6; echo
  k -n ai-platform create secret generic argus-librechat-credentials \
    --from-literal=JWT_SECRET="$(rnd 32)" \
    --from-literal=JWT_REFRESH_SECRET="$(rnd 32)" \
    --from-literal=CREDS_KEY="$(rnd 32)" \
    --from-literal=CREDS_IV="$(rnd 16)" \
    --from-literal=MEILI_MASTER_KEY="$(rnd 16)" \
    --from-literal=ALLOW_EMAIL_LOGIN=false \
    --from-literal=ALLOW_REGISTRATION=false \
    --from-literal=ALLOW_SOCIAL_LOGIN=true \
    --from-literal=ALLOW_SOCIAL_REGISTRATION=true \
    --from-literal=OPENID_ISSUER=https://keycloak.srv.int.eli-np.ro/realms/epik8s \
    --from-literal=OPENID_CLIENT_ID=argus-librechat \
    --from-literal=OPENID_CLIENT_SECRET="$LIBRECHAT_CLIENT_SECRET" \
    --from-literal=OPENID_CALLBACK_URL=/oauth/openid/callback \
    --from-literal=OPENID_SCOPE="openid profile email" \
    --from-literal=OPENID_USE_PKCE=true \
    --from-literal=OPENID_BUTTON_LABEL="Sign in with ELI Keycloak" \
    --from-literal=OPENID_AUTO_REDIRECT=true \
    --from-literal=OPENID_SESSION_SECRET="$(rnd 32)" \
    --from-literal=OPENID_REUSE_TOKENS=true \
    --from-literal=AIGW_90_API_KEY="$AIGW_90" \
    --from-literal=AIGW_WP6_API_KEY="${AIGW_WP6:-unset}"
  unset AIGW_90 AIGW_WP6
  echo "created ai-platform/argus-librechat-credentials"
fi

# --- ai-platform: ARGUS MCP instances ---------------------------------------------------------------------------
# Every key is optional. GITHUB_TOKEN (read-only, public repos) only raises GitHub's rate limit;
# KNOWLEDGE_HUB_TOKEN is for a later `source: knowledgeHub` instance. Add them with kubectl patch when needed.
if ! exists ai-platform argus-mcp-instances-credentials; then
  k -n ai-platform create secret generic argus-mcp-instances-credentials --from-literal=placeholder=unused
  echo "created ai-platform/argus-mcp-instances-credentials"
fi

# --- argus-hub: ARGUS Knowledge Hub (argus-hub/values.yaml) -----------------------------------------------------
if ! exists argus-hub argus-secrets; then
  PG=$(rnd 24)
  k -n argus-hub create secret generic argus-secrets \
    --from-literal=postgres-password="$PG" \
    --from-literal=database-url="postgresql://argus:$PG@argus-postgres:5432/argus" \
    --from-literal=token-pepper="$(openssl rand -base64 32)" \
    --from-literal=import-secrets-key="$(python3 -c 'import base64,os;print(base64.urlsafe_b64encode(os.urandom(32)).decode())')"
  unset PG
  echo "created argus-hub/argus-secrets"
fi

unset LIBRECHAT_CLIENT_SECRET
echo "done"
