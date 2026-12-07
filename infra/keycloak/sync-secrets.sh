#!/bin/bash
# Keeps the secret of the confidential client ehimaya-account-admin (realm ehimaya-staff) equal to
# KEYCLOAK_ADMIN_CLIENT_SECRET from .env. Run by the one-shot compose service keycloak-sync at every `up`.
#
# Why: the realm file says "secret": "${KEYCLOAK_ADMIN_CLIENT_SECRET}", but --import-realm only applies a realm that
# does not exist yet, and Keycloak keeps an unresolved ${...} placeholder as the literal value. A realm imported
# before the variable reached the keycloak container therefore had the placeholder text, published in the
# repository, as the secret of a client that can manage every staff account. This script corrects it, and makes
# a rotation one step: change the value in .env, then `docker compose up -d`.
#
# Uses kcadm with the master admin of .env (KEYCLOAK_ADMIN / KEYCLOAK_ADMIN_PASSWORD). If that password was changed
# in Keycloak, put the new one in .env too, otherwise this service stops with a message saying so.
# It also creates the staff realm roles added after a realm was imported (STAFF_ROLES below): --import-realm leaves
# an existing realm as it is, so a new role of the realm file would otherwise never reach an installed system.
#
# Never prints a secret. Exit 0 = in sync.
set -uo pipefail

: "${KC_URL:=http://keycloak:8080}"
: "${KEYCLOAK_ADMIN:=admin}"
: "${KEYCLOAK_ADMIN_PASSWORD:?set KEYCLOAK_ADMIN_PASSWORD}"
: "${KEYCLOAK_ADMIN_CLIENT_SECRET:?set KEYCLOAK_ADMIN_CLIENT_SECRET}"
REALM=ehimaya-staff
CLIENT=ehimaya-account-admin
KCADM=/opt/keycloak/bin/kcadm.sh
export HOME=/tmp # kcadm keeps its session in ~/.keycloak

say() { echo "keycloak-sync: $*"; }

# shellcheck disable=SC2016 # a literal ${ is what is looked for
case "$KEYCLOAK_ADMIN_CLIENT_SECRET" in
  *'${'*) say "KEYCLOAK_ADMIN_CLIENT_SECRET is a placeholder; set it in .env (openssl rand -hex 32)"; exit 1 ;;
esac
if ! [[ $KEYCLOAK_ADMIN_CLIENT_SECRET =~ ^[A-Za-z0-9._~+/=-]+$ ]]; then
  say "KEYCLOAK_ADMIN_CLIENT_SECRET may only hold letters, digits and ._~+/=- (openssl rand -hex 32)"
  exit 1
fi
if [ "${#KEYCLOAK_ADMIN_CLIENT_SECRET}" -lt 16 ]; then
  say "KEYCLOAK_ADMIN_CLIENT_SECRET must be at least 16 characters (openssl rand -hex 32)"
  exit 1
fi

# Keycloak may still be starting (first start: database schema, realm import): retry for about four minutes.
logged_in=false
for _ in $(seq 1 120); do
  if err=$("$KCADM" config credentials --server "$KC_URL" --realm master \
    --user "$KEYCLOAK_ADMIN" --password "$KEYCLOAK_ADMIN_PASSWORD" 2>&1 >/dev/null); then
    logged_in=true
    break
  fi
  if grep -qiE 'invalid_grant|invalid user credentials|401' <<<"$err"; then
    say "Keycloak refused KEYCLOAK_ADMIN / KEYCLOAK_ADMIN_PASSWORD of .env. If the master admin password was changed"
    say "in Keycloak, write the new one in .env, then run: docker compose ... up -d keycloak-sync"
    exit 1
  fi
  sleep 2
done
$logged_in || { say "Keycloak did not answer at $KC_URL"; exit 1; }

id=$("$KCADM" get clients -r "$REALM" -q "clientId=$CLIENT" --fields id --format csv --noquotes 2>/dev/null)
if [ -z "$id" ]; then
  say "client $CLIENT not found in realm $REALM (realm not imported yet?)"
  exit 1
fi

current=$("$KCADM" get "clients/$id/client-secret" -r "$REALM" --fields value --format csv --noquotes 2>/dev/null)
if [ "$current" = "$KEYCLOAK_ADMIN_CLIENT_SECRET" ]; then
  say "$CLIENT secret already in sync"
# The secret goes through stdin, never the command line (visible in the process list).
elif printf '{"secret":"%s"}' "$KEYCLOAK_ADMIN_CLIENT_SECRET" | "$KCADM" update "clients/$id" -r "$REALM" -f - >/dev/null; then
  say "$CLIENT secret updated from .env"
else
  say "could not update the secret of $CLIENT"
  exit 1
fi

# Realm roles added after the first import: name|description.
STAFF_ROLES=(
  "personnel_officer|قسم التصرف في الأفراد (جهوي أو مركزي)"
  "inspector_general|المتفقّد العام: التفقّدات الدورية (وطني)"
  "maintenance_officer|إدارة الصيانة والتصرف في الوسائل (جهوي أو مركزي)"
  "auditor|المدقق: متابعة المنظومة للقراءة فقط عبر النافذة التي يمنحها مدير النظام"
)
for entry in "${STAFF_ROLES[@]}"; do
  role=${entry%%|*}
  if "$KCADM" get "roles/$role" -r "$REALM" >/dev/null 2>&1; then
    continue
  fi
  if "$KCADM" create roles -r "$REALM" -s "name=$role" -s "description=${entry#*|}" >/dev/null; then
    say "realm role $role created"
  else
    say "could not create the realm role $role"
    exit 1
  fi
done

# The e-Himaya sign-in page on every realm (Yamen, 2026-11-08): the two realm files already say "loginTheme": "ehimaya",
# but a realm imported before keeps its theme, and the master realm (the Keycloak administration console) has
# Keycloak's own page. A realm that already has it is left alone: kcadm update sends the whole realm back, and Keycloak
# can answer that write with 409 «Realm with same name exists» while its realm cache settles after a restart (seen on
# the master realm in CI), so the write only happens when needed, and is tried again a few times.
for realm in master ehimaya-staff ehimaya-public; do
  if ! theme=$("$KCADM" get "realms/$realm" --fields loginTheme --format csv --noquotes 2>/dev/null); then
    continue
  fi
  done_theme=false
  [ "$theme" = ehimaya ] && done_theme=true
  for _ in 1 2 3 4 5; do
    $done_theme && break
    if "$KCADM" update "realms/$realm" -s loginTheme=ehimaya >/dev/null; then
      done_theme=true
    else
      sleep 3
    fi
  done
  if $done_theme; then
    say "realm $realm: e-Himaya sign-in page"
  else
    say "could not set the sign-in page of realm $realm"
    exit 1
  fi
done

# The Grafana client (profile "monitoring", docs/monitoring/grafana.md): created when GRAFANA_OAUTH_SECRET and
# GRAFANA_HOST are set in .env, then kept in sync (secret, address) at every start. Its tokens carry the audience of
# the API, the second factor (amr) and the scope of the account: Grafana asks the API who signs in
# (/api/v1/monitoring/grafana-user), and the API answers from the permissions catalogue.
if [ -n "${GRAFANA_OAUTH_SECRET:-}" ] && [ -n "${GRAFANA_HOST:-}" ]; then
  if ! [[ $GRAFANA_OAUTH_SECRET =~ ^[A-Za-z0-9._~+/=-]{16,}$ ]]; then
    say "GRAFANA_OAUTH_SECRET must be at least 16 letters, digits or ._~+/=- (openssl rand -hex 32)"
    exit 1
  fi
  if ! [[ $GRAFANA_HOST =~ ^[A-Za-z0-9.-]+(:[0-9]+)?$ ]]; then
    say "GRAFANA_HOST must be a host name (grafana.example.tn)"
    exit 1
  fi
  GCLIENT=ehimaya-grafana
  settings=$(printf '"enabled":true,"publicClient":false,"clientAuthenticatorType":"client-secret","secret":"%s","standardFlowEnabled":true,"directAccessGrantsEnabled":false,"implicitFlowEnabled":false,"serviceAccountsEnabled":false,"redirectUris":["https://%s/login/generic_oauth"],"webOrigins":["https://%s"],"attributes":{"pkce.code.challenge.method":"S256","post.logout.redirect.uris":"https://%s/*"}' \
    "$GRAFANA_OAUTH_SECRET" "$GRAFANA_HOST" "$GRAFANA_HOST" "$GRAFANA_HOST")
  mapper() { # name, type, config
    printf '{"name":"%s","protocol":"openid-connect","protocolMapper":"%s","config":%s}' "$1" "$2" "$3"
  }
  attr() {
    printf '{"user.attribute":"%s","claim.name":"%s","jsonType.label":"String","access.token.claim":"true","id.token.claim":"true","userinfo.token.claim":"true","introspection.token.claim":"true"}' "$1" "$1"
  }
  mappers="[$(mapper audience-ehimaya-api oidc-audience-mapper '{"included.client.audience":"ehimaya-api","access.token.claim":"true","id.token.claim":"false","introspection.token.claim":"true"}'),$(mapper attr-gouvernorat_code oidc-usermodel-attribute-mapper "$(attr gouvernorat_code)"),$(mapper attr-scope_level oidc-usermodel-attribute-mapper "$(attr scope_level)"),$(mapper amr oidc-amr-mapper '{"access.token.claim":"true","id.token.claim":"true","introspection.token.claim":"true"}')]"
  gid=$("$KCADM" get clients -r "$REALM" -q "clientId=$GCLIENT" --fields id --format csv --noquotes 2>/dev/null)
  # The secret goes through stdin, never the command line.
  if [ -z "$gid" ]; then
    if printf '{"clientId":"%s","name":"e-Himaya monitoring (Grafana)",%s,"protocolMappers":%s}' "$GCLIENT" "$settings" "$mappers" \
      | "$KCADM" create clients -r "$REALM" -f - >/dev/null; then
      say "client $GCLIENT created for https://$GRAFANA_HOST"
    else
      say "could not create the client $GCLIENT"
      exit 1
    fi
  elif printf '{%s}' "$settings" | "$KCADM" update "clients/$gid" -r "$REALM" -f - >/dev/null; then
    say "client $GCLIENT in sync with .env"
  else
    say "could not update the client $GCLIENT"
    exit 1
  fi
fi

# ---------------------------------------------------------------- the second factor by a code (Yamen, 2026-12-07)
# The realm file has it for a new installation; an installed staff realm gets it here, once, the same way:
#   * the attribute phone_number in the user profile (the number of the code by SMS, set from the accounts page);
#   * the flow «ehimaya second factor» in place of the single authenticator app: the app while it is still to set up
#     (first sign-in), then the member's choice at each sign-in between the app, a code by e-mail and a code by SMS;
#   * the amr references valid for the whole session (default.reference.maxAge 43200, the realm's SSO max lifespan):
#     with 0 a refreshed token lost its proof of the second factor after five minutes (401 mfa_required).
#   * the realm's SMTP server from SMTP_* of .env (password reset and e-mail verification by Keycloak), when set.
FORMS="ehimaya%20browser%20forms"
flow_rows() { # id,providerId,displayName,level,requirement,authenticationConfig of a flow and its sub-flows
  "$KCADM" get "authentication/flows/$1/executions" -r "$REALM" --format csv --noquotes \
    --fields id,providerId,displayName,level,requirement,authenticationConfig 2>/dev/null
}
fail() { say "$*"; exit 1; }

profile=$("$KCADM" get users/profile -r "$REALM" 2>/dev/null) || fail "could not read the user profile of $REALM"
if ! grep -q '"phone_number"' <<<"$profile"; then
  phone_attr='{"name":"phone_number","displayName":"Mobile / الهاتف الجوال","permissions":{"view":["admin","user"],"edit":["admin"]},"multivalued":false,"validations":{"pattern":{"pattern":"^\\+216[23459]\\d{7}$","error-message":"a Tunisian mobile number is expected (+216 and 8 digits)"}}}'
  # The first attribute list of the document is the profile's own ("attributes" : [ {).
  first='"attributes" : ['
  if printf '%s' "${profile/"$first"/"$first $phone_attr,"}" | "$KCADM" update users/profile -r "$REALM" -f - >/dev/null; then
    say "user profile: phone_number added (second factor by SMS)"
  else
    fail "could not add phone_number to the user profile of $REALM"
  fi
fi

kc() { # kcadm without its «Created new ...» lines; its error message is kept
  local err
  if err=$("$KCADM" "$@" 2>&1 >/dev/null); then return 0; fi
  echo "$err" >&2
  return 1
}
add_flow() { # parent alias (url-encoded), new alias, description
  kc create "authentication/flows/$1/executions/flow" -r "$REALM" \
    -b "{\"alias\":\"$2\",\"type\":\"basic-flow\",\"provider\":\"registration-page-form\",\"description\":\"$3\"}"
}
add_step() { # flow alias (url-encoded), provider
  kc create "authentication/flows/$1/executions/execution" -r "$REALM" -b "{\"provider\":\"$2\"}"
}
set_requirement() { # flow alias (url-encoded), execution id, requirement
  kc update "authentication/flows/$1/executions" -r "$REALM" -b "{\"id\":\"$2\",\"requirement\":\"$3\"}"
}
add_config() { # execution id, its current config (empty: none yet), alias, config JSON
  [ -n "$2" ] && return 0
  kc create "authentication/executions/$1/config" -r "$REALM" -b "{\"alias\":\"$3\",\"config\":$4}"
}
has() { # flow alias (url-encoded), level, provider or sub-flow name
  local id provider name level rest
  while IFS=, read -r id provider name level rest; do
    [ "$level" = "$2" ] && { [ "$provider" = "$3" ] || [ "$name" = "$3" ]; } && return 0
  done < <(flow_rows "$1")
  return 1
}
AMR_OTP='{"default.reference.value":"otp","default.reference.maxAge":"43200"}'
SECOND="ehimaya%20second%20factor"
SETUP="ehimaya%20app%20setup"
CHOICE="ehimaya%20second%20factor%20choice"

# Each piece is added only when missing, so a run stopped half-way is completed by the next one; the single
# authenticator app of before is removed last, once the new flow is whole.
if ! has "$FORMS" 2 ehimaya-sms-code || has "$FORMS" 0 auth-otp-form; then
  has "$FORMS" 0 "ehimaya second factor" ||
    add_flow "$FORMS" "ehimaya second factor" "The authenticator app while still to set up, then the member's choice: the app or a code by e-mail or SMS." ||
    fail "could not create the flow «ehimaya second factor»"
  for sub in "ehimaya app setup|The authenticator app, set up at the first sign-in." \
    "ehimaya second factor choice|The app, or a code by e-mail or by SMS (Try another way)."; do
    has "$SECOND" 0 "${sub%%|*}" || add_flow "$SECOND" "${sub%%|*}" "${sub#*|}" || fail "could not create the flow «${sub%%|*}»"
  done
  for step in ehimaya-condition-app-setup auth-otp-form; do
    has "$SETUP" 0 "$step" || add_step "$SETUP" "$step" ||
      fail "could not add $step (the image must carry the e-Himaya providers of 2026-12-07)"
  done
  for step in ehimaya-condition-app-setup auth-otp-form ehimaya-email-code ehimaya-sms-code; do
    has "$CHOICE" 0 "$step" || add_step "$CHOICE" "$step" ||
      fail "could not add $step (the image must carry the e-Himaya providers of 2026-12-07)"
  done
  while IFS=, read -r id provider name level _ _; do
    case "$level|$provider|$name" in
      "0||ehimaya second factor") set_requirement "$FORMS" "$id" REQUIRED ;;
      "1||ehimaya app setup" | "1||ehimaya second factor choice") set_requirement "$SECOND" "$id" CONDITIONAL ;;
    esac || fail "could not set the requirement of $name"
  done < <(flow_rows "$FORMS")
  while IFS=, read -r id provider _ _ _ config; do
    case $provider in
      ehimaya-condition-app-setup) set_requirement "$SETUP" "$id" REQUIRED ;;
      auth-otp-form) set_requirement "$SETUP" "$id" REQUIRED && add_config "$id" "$config" amr-otp-setup "$AMR_OTP" ;;
    esac || fail "could not set up the flow «ehimaya app setup»"
  done < <(flow_rows "$SETUP")
  while IFS=, read -r id provider _ _ _ config; do
    case $provider in
      ehimaya-condition-app-setup)
        set_requirement "$CHOICE" "$id" REQUIRED && add_config "$id" "$config" app-setup-done '{"ehimaya.negate":"true"}' ;;
      auth-otp-form) set_requirement "$CHOICE" "$id" ALTERNATIVE && add_config "$id" "$config" amr-otp-choice "$AMR_OTP" ;;
      ehimaya-email-code) set_requirement "$CHOICE" "$id" ALTERNATIVE && add_config "$id" "$config" amr-otp-email "$AMR_OTP" ;;
      ehimaya-sms-code) set_requirement "$CHOICE" "$id" ALTERNATIVE && add_config "$id" "$config" amr-otp-sms "$AMR_OTP" ;;
    esac || fail "could not set up the flow «ehimaya second factor choice»"
  done < <(flow_rows "$CHOICE")
  while IFS=, read -r id provider _ level _ _; do
    if [ "$level" = 0 ] && [ "$provider" = auth-otp-form ]; then
      kc delete "authentication/executions/$id" -r "$REALM" || fail "could not remove the former OTP step"
    fi
  done < <(flow_rows "$FORMS")
  # A step added by the admin API comes first: the second factor goes back after the password, as in the realm file.
  for _ in 1 2 3 4 5; do
    first_step=""
    while IFS=, read -r id provider name level _ _; do
      [ "$level" = 0 ] && { first_step="$id|$name"; break; }
    done < <(flow_rows "$FORMS")
    [ "${first_step#*|}" = "ehimaya second factor" ] || break
    kc create "authentication/executions/${first_step%%|*}/lower-priority" -r "$REALM" -b '{}' ||
      fail "could not move the second factor after the password"
  done
  say "flow «ehimaya second factor»: the app, a code by e-mail or a code by SMS"
fi

# amr references valid for the session (see above): every config of the browser flow that carries one.
while IFS=, read -r _ _ name _ _ config; do
  [ -n "$config" ] || continue
  age=$("$KCADM" get "authentication/config/$config" -r "$REALM" 2>/dev/null | sed -n 's/.*"default.reference.maxAge" : "\([0-9]*\)".*/\1/p')
  if [ -n "$age" ] && [ "$age" != 43200 ]; then
    "$KCADM" update "authentication/config/$config" -r "$REALM" -s 'config."default.reference.maxAge"=43200' >/dev/null ||
      fail "could not update the amr reference of $name"
    say "amr reference of «$name» valid for the session"
  fi
done < <(flow_rows "$FORMS")

# The realm's SMTP server (password reset, e-mail verification), from the same SMTP_* as the API. The password goes
# through stdin, never the command line.
json_text() { local v=${1//\\/\\\\}; v=${v//\"/\\\"}; printf '%s' "$v"; }
if [ -n "${SMTP_HOST:-}" ]; then
  from=${SMTP_FROM:-e-Himaya <no-reply@ehimaya.tn>}
  address=$from display=""
  if [[ $from =~ ^(.*)\<([^>]+)\>$ ]]; then
    display=${BASH_REMATCH[1]% } address=${BASH_REMATCH[2]}
  fi
  auth=false
  [ -n "${SMTP_USERNAME:-}" ] && auth=true
  starttls=${SMTP_STARTTLS:-true}
  smtp="{\"smtpServer\":{\"host\":\"$(json_text "$SMTP_HOST")\",\"port\":\"${SMTP_PORT:-587}\",\"from\":\"$(json_text "$address")\""
  smtp+=",\"fromDisplayName\":\"$(json_text "$display")\",\"starttls\":\"$starttls\",\"ssl\":\"false\",\"auth\":\"$auth\""
  if $auth; then
    smtp+=",\"user\":\"$(json_text "$SMTP_USERNAME")\",\"password\":\"$(json_text "${SMTP_PASSWORD:-}")\""
  fi
  smtp+="}}"
  done_smtp=false
  for _ in 1 2 3 4 5; do
    if printf '%s' "$smtp" | "$KCADM" update "realms/$REALM" -f - >/dev/null 2>&1; then
      done_smtp=true
      break
    fi
    sleep 3
  done
  $done_smtp && say "realm $REALM: SMTP server from .env ($SMTP_HOST)" || fail "could not set the SMTP server of $REALM"
fi
