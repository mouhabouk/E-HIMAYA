package tn.ehimaya.keycloak.staffcode;

import jakarta.ws.rs.core.MultivaluedMap;
import jakarta.ws.rs.core.Response;
import java.util.LinkedHashMap;
import java.util.Map;
import java.util.Set;
import org.keycloak.authentication.AuthenticationFlowContext;
import org.keycloak.authentication.AuthenticationFlowError;
import org.keycloak.authentication.Authenticator;
import org.keycloak.events.Errors;
import org.keycloak.forms.login.LoginFormsProvider;
import org.keycloak.models.KeycloakSession;
import org.keycloak.models.RealmModel;
import org.keycloak.models.UserModel;
import tn.ehimaya.keycloak.otp.KeycloakOtpStore;
import tn.ehimaya.keycloak.otp.OtpService;

/**
 * Second factor of the staff realm by a code sent to the member (Yamen 2026-12-07): by e-mail through the Office's
 * SMTP server ({@code ehimaya-email-code}) or by SMS ({@code ehimaya-sms-code}). It sits next to the authenticator
 * app (auth-otp-form) as an ALTERNATIVE of the flow «ehimaya second factor»: the member picks the way at each sign-in
 * («Try another way»), and the token carries {@code amr = otp} whichever way was used.
 *
 * <p>The code follows the SMS sign-in rules ({@link OtpService}: 6 digits, 5 minutes, 3 tries, one code a minute and
 * five an hour) and only its salted hash is kept. The API sends it, and refuses a way the system administrator
 * withholds from the member.
 */
public final class StaffCodeAuthenticator implements Authenticator {

    static final String TEMPLATE = "ehimaya-staff-code.ftl";
    static final String CONFIGURE_TOTP = "CONFIGURE_TOTP";
    private static final Set<String> LOCALES = Set.of("ar", "fr", "en");

    private final String channel;
    private final CodeSender sender;

    StaffCodeAuthenticator(String channel, CodeSender sender) {
        this.channel = channel;
        this.sender = sender;
    }

    private String key(UserModel user) {
        return "staff-" + channel + ":" + user.getId();
    }

    private static String locale(AuthenticationFlowContext context) {
        String code = context.getSession().getContext().resolveLocale(context.getUser()).getLanguage();
        return LOCALES.contains(code) ? code : "ar";
    }

    @Override
    public void authenticate(AuthenticationFlowContext context) {
        // Reached when the member picks this way (or it is the only one they have): the code leaves at once.
        send(context);
    }

    private void send(AuthenticationFlowContext context) {
        OtpService otp = new OtpService(new KeycloakOtpStore(context.getSession()));
        String key = key(context.getUser());
        OtpService.Issued issued = otp.issue(key, System.currentTimeMillis() / 1000);
        switch (issued.status()) {
            case TOO_SOON -> context.challenge(page(context, "ehimayaCodeTooSoon", true, null));
            case HOURLY_LIMIT -> context.challenge(page(context, "ehimayaCodeLimit", false, null));
            case ISSUED -> {
                CodeSender.Result result =
                        sender.send(context.getUser().getId(), channel, issued.code(), locale(context));
                if (!result.sent()) {
                    otp.discard(key);
                    String message = switch (result.status()) {
                        case "hidden" -> "ehimayaCodeHidden";
                        case "no_address" -> "ehimayaCodeNoAddress-" + channel;
                        default -> "ehimayaCodeUnavailable";
                    };
                    context.challenge(page(context, message, false, null));
                    return;
                }
                context.getAuthenticationSession().setAuthNote("ehimaya-code-to", result.to() == null ? "" : result.to());
                context.getAuthenticationSession()
                        .setAuthNote("ehimaya-code-sim", Boolean.toString(result.simulated()));
                context.challenge(page(context, null, true, null));
            }
        }
    }

    private Response page(AuthenticationFlowContext context, String error, boolean codeField, String fieldError) {
        Map<String, Object> bean = new LinkedHashMap<>();
        bean.put("channel", channel);
        String to = context.getAuthenticationSession().getAuthNote("ehimaya-code-to");
        bean.put("to", to == null ? "" : to);
        // SIMULATION: true while the message goes to a development gateway; the page shows the amber [SIM] badge.
        bean.put("simulated", "true".equals(context.getAuthenticationSession().getAuthNote("ehimaya-code-sim")));
        bean.put("codeField", codeField);
        bean.put("resendAfter", OtpService.RESEND_GAP_S);
        LoginFormsProvider form = context.form().setAttribute("ehimayaCode", bean);
        if (fieldError != null) {
            form.addError(new org.keycloak.models.utils.FormMessage("otp", fieldError));
        } else if (error != null) {
            form.setError(error);
        }
        return form.createForm(TEMPLATE);
    }

    @Override
    public void action(AuthenticationFlowContext context) {
        MultivaluedMap<String, String> form = context.getHttpRequest().getDecodedFormParameters();
        if (form.containsKey("resend")) {
            send(context);
            return;
        }
        String code = form.getFirst("otp");
        if (code == null || !code.trim().matches("\\d{6}")) {
            context.challenge(page(context, null, true, "ehimayaCodeMissing"));
            return;
        }
        OtpService otp = new OtpService(new KeycloakOtpStore(context.getSession()));
        OtpService.Checked checked = otp.check(key(context.getUser()), code.trim(), System.currentTimeMillis() / 1000);
        switch (checked.status()) {
            case OK -> context.success();
            case EXPIRED -> {
                context.getEvent().user(context.getUser()).error(Errors.EXPIRED_CODE);
                context.failureChallenge(
                        AuthenticationFlowError.EXPIRED_CODE, page(context, "ehimayaCodeExpired", false, null));
            }
            case WRONG -> {
                context.getEvent().user(context.getUser()).error(Errors.INVALID_USER_CREDENTIALS);
                // Counts towards the realm's brute-force protection, like a wrong authenticator code.
                boolean again = checked.triesLeft() > 0;
                context.failureChallenge(
                        AuthenticationFlowError.INVALID_CREDENTIALS,
                        again
                                ? page(context, null, true, "ehimayaCodeWrong")
                                : page(context, "ehimayaCodeExpired", false, null));
            }
        }
    }

    @Override
    public boolean requiresUser() {
        return true;
    }

    @Override
    public boolean configuredFor(KeycloakSession session, RealmModel realm, UserModel user) {
        // A member who still has to set up the authenticator app (first sign-in, or after «reset the second factor»)
        // follows the usual path: password change, then the app's enrolment. The codes come as a choice afterwards.
        // Otherwise the way is always configured: Keycloak lists every way of the flow whatever this answers (and
        // shows an error page for a way it finds not configured), so the API decides when the code is asked for and
        // the page says why a way is closed (no address, withheld by the administrator) and offers the others.
        return user.getRequiredActionsStream().noneMatch(CONFIGURE_TOTP::equals);
    }

    @Override
    public void setRequiredActions(KeycloakSession session, RealmModel realm, UserModel user) {}

    @Override
    public void close() {}
}
