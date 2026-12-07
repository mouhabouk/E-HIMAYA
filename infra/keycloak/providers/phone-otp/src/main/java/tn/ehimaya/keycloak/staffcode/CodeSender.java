package tn.ehimaya.keycloak.staffcode;

/** Sends a staff member's second-factor code through the e-Himaya API, by e-mail or by SMS. */
public interface CodeSender {

    /**
     * @param status    {@code sent}, {@code hidden} (the administrator withholds this way for the member),
     *                  {@code no_address} (no e-mail or mobile number on the account) or {@code unavailable}
     * @param to        the masked address the code went to (shown on the page), or null
     * @param simulated SIMULATION: the message went to a development gateway (mailpit, notify-sim)
     */
    record Result(String status, String to, boolean simulated) {
        public boolean sent() {
            return "sent".equals(status);
        }
    }

    Result send(String userId, String channel, String code, String locale);
}
