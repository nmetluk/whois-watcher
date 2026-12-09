"""SentNotification types verified against current senders, not guessed prefixes."""

SSL_TYPES = frozenset(
    {"ssl_expiry", "ssl_issuer_change", "ssl_not_after_change", "ssl_unreachable", "ssl_reachable"}
)
CHANGE_TYPES = frozenset(
    {
        "ns_change",
        "registrar_change",
        "status_change",
        "expiry_change",
        "registrant_change",
        "problem",
        "dns_a_change",
        "dns_aaaa_change",
        "dns_ns_change",
        "dns_ns_mismatch_detected",
        "dns_ns_mismatch_resolved",
        "dns_unreachable",
        "dns_reachable",
        "email_mx_change",
        "email_spf_change",
        "email_dmarc_change",
        "email_dkim_change",
        "email_unreachable",
        "email_reachable",
        "subdomain_new",
        "subdomain_removed",
        "wishlist_available",
    }
)
