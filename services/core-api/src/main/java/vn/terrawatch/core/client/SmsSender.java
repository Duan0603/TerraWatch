package vn.terrawatch.core.client;

import java.net.ConnectException;
import java.net.http.HttpConnectTimeoutException;

/** Sends one SMS to one phone number. Never throws: failures come back in {@link Result}. */
public interface SmsSender {
    /** {@code retryable}: the provider surely did not take the message. An unknown outcome is not: nobody gets the same SMS twice. */
    record Result(boolean ok, boolean retryable, String providerMessageId, String error) {
        public static Result sent(String sid) { return new Result(true, false, sid, null); }
        public static Result failed(String error) { return new Result(false, false, null, error); }
        public static Result retry(String error) { return new Result(false, true, null, error); }

        /** Only a connection that was never made proves that nothing was sent. */
        static Result unreachable(String error, Exception e) {
            return e instanceof ConnectException || e instanceof HttpConnectTimeoutException ? retry(error) : failed(error);
        }
    }

    Result send(String phoneNumber, String body);
}

