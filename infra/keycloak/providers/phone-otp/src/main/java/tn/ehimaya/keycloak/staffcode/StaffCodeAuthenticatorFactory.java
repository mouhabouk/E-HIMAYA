package tn.ehimaya.keycloak.staffcode;

import java.util.List;
import org.jboss.logging.Logger;
import org.keycloak.Config;
import org.keycloak.authentication.Authenticator;
import org.keycloak.authentication.AuthenticatorFactory;
import org.keycloak.models.AuthenticationExecutionModel;
import org.keycloak.models.KeycloakSession;
import org.keycloak.models.KeycloakSessionFactory;
import org.keycloak.provider.ProviderConfigProperty;

/**
 * The two ways of {@link StaffCodeAuthenticator}: {@code ehimaya-email-code} and {@code ehimaya-sms-code}. Settings
 * come from the container environment, as for {@code ehimaya-phone-otp}: {@code EHIMAYA_API_INTERNAL_URL} (default
 * http://api:8000) and {@code OTP_SMS_SECRET}. Without the secret no code is issued and the page says the way is
 * unavailable; the authenticator app stays.
 */
public abstract class StaffCodeAuthenticatorFactory implements AuthenticatorFactory {

    private static final Logger LOG = Logger.getLogger(StaffCodeAuthenticatorFactory.class);
    private static final AuthenticationExecutionModel.Requirement[] REQUIREMENTS = {
        AuthenticationExecutionModel.Requirement.ALTERNATIVE,
        AuthenticationExecutionModel.Requirement.REQUIRED,
        AuthenticationExecutionModel.Requirement.DISABLED,
    };

    private CodeSender sender;

    protected abstract String channel();

    @Override
    public void init(Config.Scope config) {
        String url = System.getenv().getOrDefault("EHIMAYA_API_INTERNAL_URL", "http://api:8000");
        String secret = System.getenv("OTP_SMS_SECRET");
        if (secret == null || secret.length() < 24) {
            LOG.warnf("%s: OTP_SMS_SECRET is not set (24 characters or more), codes by %s are off", getId(), channel());
            sender = (user, channel, code, locale) -> new CodeSender.Result("unavailable", null, false);
        } else {
            sender = new ApiCodeSender(url, secret);
        }
    }

    @Override
    public Authenticator create(KeycloakSession session) {
        return new StaffCodeAuthenticator(channel(), sender);
    }

    @Override
    public String getReferenceCategory() {
        return "otp";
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
        // The amr reference of the execution (config alias amr-otp-email / amr-otp-sms: "otp").
        return List.of(
                new ProviderConfigProperty(
                        "default.reference.value", "Authentication reference", "amr value", ProviderConfigProperty.STRING_TYPE, "otp"),
                new ProviderConfigProperty(
                        "default.reference.maxAge", "Reference max age", "seconds", ProviderConfigProperty.STRING_TYPE, "0"));
    }

    @Override
    public void postInit(KeycloakSessionFactory factory) {}

    @Override
    public void close() {}

    /** Code by e-mail, through the SMTP server of the API (SMTP_HOST ... in .env). */
    public static final class Email extends StaffCodeAuthenticatorFactory {
        public static final String ID = "ehimaya-email-code";

        @Override
        protected String channel() {
            return "email";
        }

        @Override
        public String getId() {
            return ID;
        }

        @Override
        public String getDisplayType() {
            return "e-Himaya code by e-mail (staff second factor)";
        }

        @Override
        public String getHelpText() {
            return "Sends a 6-digit code to the member's e-mail address through the e-Himaya API.";
        }
    }

    /** Code by SMS, through the SMS provider of the API (the same as the citizens' sign-in code). */
    public static final class Sms extends StaffCodeAuthenticatorFactory {
        public static final String ID = "ehimaya-sms-code";

        @Override
        protected String channel() {
            return "sms";
        }

        @Override
        public String getId() {
            return ID;
        }

        @Override
        public String getDisplayType() {
            return "e-Himaya code by SMS (staff second factor)";
        }

        @Override
        public String getHelpText() {
            return "Sends a 6-digit code by SMS to the member's mobile number (attribute phone_number).";
        }
    }
}
