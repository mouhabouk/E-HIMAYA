package tn.ehimaya.keycloak.staffcode;

import java.util.List;
import org.keycloak.Config;
import org.keycloak.authentication.AuthenticationFlowContext;
import org.keycloak.authentication.authenticators.conditional.ConditionalAuthenticator;
import org.keycloak.authentication.authenticators.conditional.ConditionalAuthenticatorFactory;
import org.keycloak.models.AuthenticationExecutionModel;
import org.keycloak.models.KeycloakSession;
import org.keycloak.models.KeycloakSessionFactory;
import org.keycloak.models.RealmModel;
import org.keycloak.models.UserModel;
import org.keycloak.provider.ProviderConfigProperty;

/**
 * {@code ehimaya-condition-app-setup}: true while the member still has to set up the authenticator app (required
 * action CONFIGURE_TOTP: first sign-in, or after «reset the second factor»). It opens the sub-flow «ehimaya app
 * setup», where the app is REQUIRED as before 2026-12-07. With the setting {@code ehimaya.negate=true} (config
 * «app-setup-done») it opens the sub-flow «ehimaya second factor choice»: the app or a code, the member's choice.
 */
public final class AppSetupPendingCondition implements ConditionalAuthenticator, ConditionalAuthenticatorFactory {

    public static final String ID = "ehimaya-condition-app-setup";
    public static final String NEGATE = "ehimaya.negate";
    private static final AuthenticationExecutionModel.Requirement[] REQUIREMENTS = {
        AuthenticationExecutionModel.Requirement.REQUIRED, AuthenticationExecutionModel.Requirement.DISABLED,
    };

    @Override
    public boolean matchCondition(AuthenticationFlowContext context) {
        UserModel user = context.getUser();
        boolean pending = user != null
                && user.getRequiredActionsStream().anyMatch(StaffCodeAuthenticator.CONFIGURE_TOTP::equals);
        boolean negate = context.getAuthenticatorConfig() != null
                && "true".equals(context.getAuthenticatorConfig().getConfig().get(NEGATE));
        return user != null && pending != negate;
    }

    @Override
    public void action(AuthenticationFlowContext context) {}

    @Override
    public boolean requiresUser() {
        return true;
    }

    @Override
    public void setRequiredActions(KeycloakSession session, RealmModel realm, UserModel user) {}

    @Override
    public ConditionalAuthenticator getSingleton() {
        return this;
    }

    @Override
    public String getId() {
        return ID;
    }

    @Override
    public String getDisplayType() {
        return "e-Himaya condition: authenticator app still to set up";
    }

    @Override
    public String getHelpText() {
        return "True while the user has the required action CONFIGURE_TOTP.";
    }

    @Override
    public boolean isConfigurable() {
        return true;
    }

    @Override
    public AuthenticationExecutionModel.Requirement[] getRequirementChoices() {
        return REQUIREMENTS;
    }

    @Override
    public boolean isUserSetupAllowed() {
        return false;
    }

    @Override
    public List<ProviderConfigProperty> getConfigProperties() {
        return List.of(new ProviderConfigProperty(
                NEGATE, "Negate", "True when the app is already set up.", ProviderConfigProperty.BOOLEAN_TYPE, false));
    }

    @Override
    public void init(Config.Scope config) {}

    @Override
    public void postInit(KeycloakSessionFactory factory) {}

    @Override
    public void close() {}
}
