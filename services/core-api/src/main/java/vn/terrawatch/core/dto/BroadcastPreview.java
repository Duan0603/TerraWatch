package vn.terrawatch.core.dto;

/** Who a broadcast to this area would reach right now: push subscribers, registered phones, and SMS subscribers.
 *  {@code smsText} is the exact SMS, only when the risk level and phase were given. */
public record BroadcastPreview(int areaId, String areaName, int subscribers, int devices, int smsSubscribers,
                               String smsText) {}
