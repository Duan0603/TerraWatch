package vn.terrawatch.core.client;

import java.util.Map;

/** Sends one push message to one phone through Firebase Cloud Messaging. Never throws: failures come back in {@link Result}. */
public interface FcmSender {
    record Message(String title, String body, Map<String, String> data) {}

    /** {@code unregistered}: FCM says the token is no longer valid and should be forgotten. {@code retryable}: FCM surely did not take the message. */
    record Result(boolean ok, boolean unregistered, boolean retryable, String error) {
        public static Result sent() {
            return new Result(true, false, false, null);
        }

        public static Result failed(String error) {
            return new Result(false, false, false, error);
        }

        public static Result retry(String error) {
            return new Result(false, false, true, error);
        }

        public static Result unregisteredToken(String error) {
            return new Result(false, true, false, error);
        }
    }

    Result send(String fcmToken, Message message);
}

