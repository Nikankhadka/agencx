// AUTO-GENERATED from the backend OpenAPI schema by scripts/gen-api-types.mjs.
// Do not edit by hand; run `npm run gen:types` to refresh.

export interface paths {
    "/api/tenants": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /** Signup */
        post: operations["signup_api_tenants_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/tenants/me": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** Me */
        get: operations["me_api_tenants_me_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/platform/ping": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** Ping */
        get: operations["ping_api_platform_ping_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/platform/metrics": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** Get Metrics */
        get: operations["get_metrics_api_platform_metrics_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/platform/tenants": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** List Tenants */
        get: operations["list_tenants_api_platform_tenants_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/platform/tenants/{tenant_id}": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        /** Update Tenant Status */
        patch: operations["update_tenant_status_api_platform_tenants__tenant_id__patch"];
        trace?: never;
    };
    "/api/public/tenant/{slug}": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** Resolve Tenant */
        get: operations["resolve_tenant_api_public_tenant__slug__get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/public/tenant/{slug}/payment/{payment_id}": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** Get Public Payment */
        get: operations["get_public_payment_api_public_tenant__slug__payment__payment_id__get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/public/tenant/{slug}/storefront": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** Storefront */
        get: operations["storefront_api_public_tenant__slug__storefront_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/public/tenant/{slug}/cover": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** Cover */
        get: operations["cover_api_public_tenant__slug__cover_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/onboarding/state": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** Get State */
        get: operations["get_state_api_onboarding_state_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/onboarding/selling-mode/suggestion": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /**
         * Get Selling Mode Suggestion
         * @description 32: the inference, the signals it scored, and the stored config if any.
         *
         *     Deterministic and model-free - the owner's confirmation is answering a value
         *     that was already computed, which is what makes it one tap.
         */
        get: operations["get_selling_mode_suggestion_api_onboarding_selling_mode_suggestion_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/onboarding/selling-mode": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /**
         * Get Selling Mode
         * @description The stored ordering block, with the summary rendered from it.
         *
         *     No selling mode confirmed yet is a null pair, not a 404: the review card has
         *     to be able to ask "what is there?" on a tenant that has not answered.
         */
        get: operations["get_selling_mode_api_onboarding_selling_mode_get"];
        put?: never;
        /**
         * Post Selling Mode
         * @description Confirm or correct the mode: no model call, and the cursor advances.
         *
         *     One statement writes the record's ``selling_mode`` gate and
         *     ``tenant_config.config.ordering``, so the interview can never believe it
         *     asked a question the product has no answer to.
         */
        post: operations["post_selling_mode_api_onboarding_selling_mode_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/onboarding/suggestions": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** Get Suggestions */
        get: operations["get_suggestions_api_onboarding_suggestions_get"];
        /** Put Suggestions */
        put: operations["put_suggestions_api_onboarding_suggestions_put"];
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/onboarding/knowledge/batch": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        /** Save Onboarding Knowledge Batch */
        put: operations["save_onboarding_knowledge_batch_api_onboarding_knowledge_batch_put"];
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/onboarding/source": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /**
         * Post Source
         * @description 29: a file answers the source stage.
         *
         *     Same validation edge as every other upload - the allowlist, the size cap
         *     and the empty-file check all come from ``_reject_upload`` so this door
         *     cannot drift from the Knowledge screen's. One read of the file fills the
         *     profile blanks and returns the reviewed candidates as onboarding state.
         */
        post: operations["post_source_api_onboarding_source_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/onboarding/source/url": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /**
         * Post Source Url
         * @description 31: read one link, or replace a source in place, in one call.
         *
         *     A page the site reader cannot read is a 422 naming the failure category and
         *     writes nothing. A confirmed onboarding is a 409.
         */
        post: operations["post_source_url_api_onboarding_source_url_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/onboarding/knowledge/{document_id}": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        /** Save Onboarding Knowledge */
        put: operations["save_onboarding_knowledge_api_onboarding_knowledge__document_id__put"];
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/onboarding/message": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /** Post Message */
        post: operations["post_message_api_onboarding_message_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/onboarding/message/stream": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /** Post Message Stream */
        post: operations["post_message_stream_api_onboarding_message_stream_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/onboarding/confirm": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /** Confirm */
        post: operations["confirm_api_onboarding_confirm_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/knowledge": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** List Documents */
        get: operations["list_documents_api_knowledge_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/knowledge/upload": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /** Upload Document */
        post: operations["upload_document_api_knowledge_upload_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/knowledge/{document_id}/reprocess": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /** Reprocess Document */
        post: operations["reprocess_document_api_knowledge__document_id__reprocess_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/knowledge/{document_id}/retry-draft": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /**
         * Retry Draft
         * @description Retry a failed draft, including embed failures, and return it to review.
         *     Re-reads stored source data when needed and never publishes anything -
         *     saving is still a separate owner action.
         */
        post: operations["retry_draft_api_knowledge__document_id__retry_draft_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/knowledge/urls": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /** Ingest Url */
        post: operations["ingest_url_api_knowledge_urls_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/knowledge/records": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /**
         * List Records
         * @description Everything the assistant knows, as readable sections.
         */
        get: operations["list_records_api_knowledge_records_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/knowledge/drafts/upload": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /**
         * Draft From Upload
         * @description Read a file and return it as sections to review. Nothing is embedded yet -
         *     a draft answers no customer question until it is saved.
         */
        post: operations["draft_from_upload_api_knowledge_drafts_upload_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/knowledge/drafts/url": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /**
         * Draft From Url
         * @description Read a page and return it as sections to review (see /drafts/upload).
         */
        post: operations["draft_from_url_api_knowledge_drafts_url_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/knowledge/records/{document_id}": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** Get Record */
        get: operations["get_record_api_knowledge_records__document_id__get"];
        /**
         * Save Record
         * @description Save the owner's reviewed sections and make them answerable.
         */
        put: operations["save_record_api_knowledge_records__document_id__put"];
        post?: never;
        /** Delete Record */
        delete: operations["delete_record_api_knowledge_records__document_id__delete"];
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/knowledge/records/{document_id}/source": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** Get Source Detail */
        get: operations["get_source_detail_api_knowledge_records__document_id__source_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/business/page": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** Get Booking Page */
        get: operations["get_booking_page_api_business_page_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/business/links": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        /** Patch Links */
        patch: operations["patch_links_api_business_links_patch"];
        trace?: never;
    };
    "/api/business/offerings": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** List Offerings */
        get: operations["list_offerings_api_business_offerings_get"];
        put?: never;
        /** Post Offering */
        post: operations["post_offering_api_business_offerings_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/business/offering-categories": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** List Offering Categories */
        get: operations["list_offering_categories_api_business_offering_categories_get"];
        put?: never;
        /** Post Offering Category */
        post: operations["post_offering_category_api_business_offering_categories_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/business/offering-categories/{category_id}": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        post?: never;
        /** Remove Offering Category */
        delete: operations["remove_offering_category_api_business_offering_categories__category_id__delete"];
        options?: never;
        head?: never;
        /** Patch Offering Category */
        patch: operations["patch_offering_category_api_business_offering_categories__category_id__patch"];
        trace?: never;
    };
    "/api/business/offerings/{offering_id}": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        post?: never;
        /** Remove Offering */
        delete: operations["remove_offering_api_business_offerings__offering_id__delete"];
        options?: never;
        head?: never;
        /** Patch Offering */
        patch: operations["patch_offering_api_business_offerings__offering_id__patch"];
        trace?: never;
    };
    "/api/business/profile": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** Get Profile */
        get: operations["get_profile_api_business_profile_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        /** Patch Profile */
        patch: operations["patch_profile_api_business_profile_patch"];
        trace?: never;
    };
    "/api/business/cover": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** Get Cover */
        get: operations["get_cover_api_business_cover_get"];
        /** Put Cover */
        put: operations["put_cover_api_business_cover_put"];
        post?: never;
        /** Delete Cover */
        delete: operations["delete_cover_api_business_cover_delete"];
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/business/offerings/{offering_id}/media/upload": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        /** Upload Offering Media */
        put: operations["upload_offering_media_api_business_offerings__offering_id__media_upload_put"];
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/business/offerings/{offering_id}/media/url": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        /** Set Offering Media Url */
        put: operations["set_offering_media_url_api_business_offerings__offering_id__media_url_put"];
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/business/offerings/{offering_id}/media": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        post?: never;
        /** Remove Offering Media */
        delete: operations["remove_offering_media_api_business_offerings__offering_id__media_delete"];
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/chat": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /** Chat */
        post: operations["chat_api_chat_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/chat/handoff": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /**
         * Handoff
         * @description The deterministic handoff endpoint for the customer surface.
         *
         *     Records the same escalation row the assistant's ``create_escalation`` tool
         *     would, then streams the same handoff reply, with the one contact ask when
         *     name/email are still missing. No agent turn runs, so the handoff never
         *     depends on the model choosing the tool.
         *
         *     Branches (all resolve before the stream starts, so a failure is still a
         *     Problem Details response rather than a half-open event stream):
         *
         *     - Unknown/inactive slug -> 404; a conversation id that is not this tenant's
         *       -> 404 (the slug scopes the lookup, same trust model as POST /api/chat).
         *     - ``human``: a staff member already took the conversation over. Do not
         *       create a new handoff; stream ``conversation`` -> ``handoff`` -> ``done``,
         *       the human-handled shape, because the human is already there.
         *     - ``escalated`` (a tenant limit stopped it): terminal and closed. Do not
         *       reopen it and do not write a row; stream ``conversation`` -> ``escalated``
         *       -> ``done``, the same shape POST /api/chat returns for a limit stop.
         *     - Otherwise: write the deduped escalation row and stream the handoff reply
         *       plus the one ask when contact is incomplete. If an escalation is already
         *       open, the dedupe makes the write a no-op and no second reply/ask is sent -
         *       only the ``handoff`` event, so the client's poll still starts.
         *
         *     Never terminal: the conversation stays open (C-5). The row lives in the
         *     owner's queue; operational alerts may reference the conversation.
         */
        post: operations["handoff_api_chat_handoff_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/chat/{conversation_id}/messages": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /**
         * Get Conversation Messages
         * @description T-031: unauthenticated transcript poll for the customer surface - the
         *     only way a resolved escalation's human_agent reply reaches an
         *     already-open customer tab (no push/websocket mechanism exists anywhere
         *     in this codebase). Trust model matches POST /api/chat's conversation_id:
         *     knowing the UUID is the capability, same as the rest of this bare
         *     customer surface (no login).
         *
         *     ``after`` lets a client that already has the transcript up to some
         *     timestamp poll for only what's new, rather than re-fetching the whole
         *     history on every 5s tick.
         */
        get: operations["get_conversation_messages_api_chat__conversation_id__messages_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/conversations": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /**
         * List Conversations
         * @description RF-14/D38: one page of the owner's Chats queue plus the server total and
         *     the per-tab counts, all computed over the tenant's complete dataset.
         */
        get: operations["list_conversations_api_conversations_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/conversations/{conversation_id}": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** Get Conversation */
        get: operations["get_conversation_api_conversations__conversation_id__get"];
        put?: never;
        post?: never;
        /**
         * Delete Conversation
         * @description T-028: the owner deletes one customer conversation, permanently.
         *     404 for an unknown one, 409 when it holds a quote (see service.py).
         */
        delete: operations["delete_conversation_api_conversations__conversation_id__delete"];
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/conversations/{conversation_id}/resolve": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /**
         * Resolve Conversation
         * @description D44: the owner's one conversation-level resolve. Closes any open
         *     escalation, writes the owner-only stamp, and takes the optional message.
         *
         *     Owner-only: staff can take over and reply, but closing a thread is the
         *     owner's call. Idempotent - resolving an already-resolved thread is a 204
         *     no-op. A customer reply reopens it (chat.service.resolve_conversation).
         */
        post: operations["resolve_conversation_api_conversations__conversation_id__resolve_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/conversations/{conversation_id}/read": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /**
         * Mark Conversation Read
         * @description RF-18: the owner opened the thread. Idempotent, and the marker only ever
         *     moves forward, so a repeat call on an already-read conversation succeeds.
         */
        post: operations["mark_conversation_read_api_conversations__conversation_id__read_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/conversations/{conversation_id}/takeover": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /**
         * Take Over Conversation
         * @description C-6: the staff member is the voice now; the assistant stays silent until
         *     handed back. Available on any conversation, not only a flagged one - a
         *     business steps into its own conversations whenever it wants to.
         */
        post: operations["take_over_conversation_api_conversations__conversation_id__takeover_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/conversations/{conversation_id}/handback": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /**
         * Hand Back Conversation
         * @description C-6: the assistant resumes. The takeover interlude stays in the history,
         *     so its next turn reads what the human said rather than contradicting it.
         */
        post: operations["hand_back_conversation_api_conversations__conversation_id__handback_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/conversations/{conversation_id}/reply": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /**
         * Reply As Human
         * @description C-6: a staff member's own words into the customer's open chat, picked up
         *     by the transcript poll C-5 left running.
         *
         *     Requires the conversation to be taken over first: replying underneath a
         *     live assistant would put two voices in one thread, each unaware of the
         *     other mid-turn.
         */
        post: operations["reply_as_human_api_conversations__conversation_id__reply_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/escalations": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** List Escalations */
        get: operations["list_escalations_api_escalations_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/escalations/{escalation_id}/claim": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /** Claim Escalation */
        post: operations["claim_escalation_api_escalations__escalation_id__claim_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/escalations/{escalation_id}/resolve": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /** Resolve Escalation */
        post: operations["resolve_escalation_api_escalations__escalation_id__resolve_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/pricing/rules": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** List Pricing Rules */
        get: operations["list_pricing_rules_api_pricing_rules_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/pricing/rules/{rule_id}": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        /** Update Pricing Rule */
        patch: operations["update_pricing_rule_api_pricing_rules__rule_id__patch"];
        trace?: never;
    };
    "/api/pricing/catalog": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** List Catalog Items */
        get: operations["list_catalog_items_api_pricing_catalog_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/dashboards/costs": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** Get Cost Dashboard */
        get: operations["get_cost_dashboard_api_dashboards_costs_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/dashboards/evals": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** Get Eval Dashboard */
        get: operations["get_eval_dashboard_api_dashboards_evals_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/orders": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** List Orders */
        get: operations["list_orders_api_orders_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/orders/{order_id}": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** Get Order */
        get: operations["get_order_api_orders__order_id__get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/orders/{order_id}/mark-paid": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /** Mark Order Paid */
        post: operations["mark_order_paid_api_orders__order_id__mark_paid_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/orders/{order_id}/accept": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /** Accept Order */
        post: operations["accept_order_api_orders__order_id__accept_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/orders/{order_id}/decline": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /** Decline Order */
        post: operations["decline_order_api_orders__order_id__decline_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/orders/{order_id}/ready": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /** Ready Order */
        post: operations["ready_order_api_orders__order_id__ready_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/orders/{order_id}/fulfill": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /** Fulfill Order */
        post: operations["fulfill_order_api_orders__order_id__fulfill_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/orders/{order_id}/complete": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /** Complete Order */
        post: operations["complete_order_api_orders__order_id__complete_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/orders/{order_id}/cancel": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /** Cancel Order */
        post: operations["cancel_order_api_orders__order_id__cancel_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/orders/{order_id}/no-show": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /** No Show Order */
        post: operations["no_show_order_api_orders__order_id__no_show_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/payments": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** List Payments */
        get: operations["list_payments_api_payments_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/payments/{payment_id}/mark-paid": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /** Mark Payment Paid */
        post: operations["mark_payment_paid_api_payments__payment_id__mark_paid_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/payments/{payment_id}/refund": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /** Refund Payment */
        post: operations["refund_payment_api_payments__payment_id__refund_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/leads": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** List Leads */
        get: operations["list_leads_api_leads_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/schedule": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** Get Schedule */
        get: operations["get_schedule_api_schedule_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/availability/exceptions": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /** Create Availability Exception */
        post: operations["create_availability_exception_api_availability_exceptions_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/health": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /**
         * Health
         * @description Readiness probe (the ALB target-group health check). Pings the DB so an
         *     instance that can't reach Postgres is pulled from rotation instead of
         *     serving 500s.
         */
        get: operations["health_health_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
}
export type webhooks = Record<string, never>;
export interface components {
    schemas: {
        /** AvailabilityExceptionCreate */
        AvailabilityExceptionCreate: {
            /**
             * Pool Id
             * Format: uuid
             */
            pool_id: string;
            /**
             * Starts At
             * Format: date-time
             */
            starts_at: string;
            /**
             * Ends At
             * Format: date-time
             */
            ends_at: string;
            /**
             * Kind
             * @enum {string}
             */
            kind: "blocked" | "extra";
            /**
             * Note
             * @default
             */
            note: string;
        };
        /** AvailabilityExceptionResponse */
        AvailabilityExceptionResponse: {
            /**
             * Id
             * Format: uuid
             */
            id: string;
            /**
             * Pool Id
             * Format: uuid
             */
            pool_id: string;
            /**
             * Starts At
             * Format: date-time
             */
            starts_at: string;
            /**
             * Ends At
             * Format: date-time
             */
            ends_at: string;
            /** Kind */
            kind: string;
            /** Note */
            note: string;
            /**
             * Created At
             * Format: date-time
             */
            created_at: string;
        };
        /** Body_draft_from_upload_api_knowledge_drafts_upload_post */
        Body_draft_from_upload_api_knowledge_drafts_upload_post: {
            /** File */
            file: string;
        };
        /** Body_post_source_api_onboarding_source_post */
        Body_post_source_api_onboarding_source_post: {
            /** File */
            file: string;
        };
        /** Body_put_cover_api_business_cover_put */
        Body_put_cover_api_business_cover_put: {
            /** File */
            file: string;
        };
        /** Body_upload_document_api_knowledge_upload_post */
        Body_upload_document_api_knowledge_upload_post: {
            /** File */
            file: string;
            /** Doc Type */
            doc_type: string;
        };
        /** Body_upload_offering_media_api_business_offerings__offering_id__media_upload_put */
        Body_upload_offering_media_api_business_offerings__offering_id__media_upload_put: {
            /** File */
            file: string;
        };
        /** BookingPageOffering */
        BookingPageOffering: {
            /**
             * Id
             * Format: uuid
             */
            id: string;
            /** Name */
            name: string;
            /** Description */
            description: string;
            /** Price Cents */
            price_cents: number | null;
            /** Pricing Wording */
            pricing_wording?: string | null;
            /** Category */
            category?: string | null;
            /** Category Id */
            category_id?: string | null;
            /** Categories */
            categories?: components["schemas"]["OfferingCategoryMembershipResponse"][];
            media?: components["schemas"]["OfferingMedia"] | null;
        };
        /** BookingPageResponse */
        BookingPageResponse: {
            /** Slug */
            slug: string;
            /** Name */
            name: string;
            /** Tagline */
            tagline: string | null;
            /** Description */
            description?: string | null;
            /** Business Contact */
            business_contact?: string | null;
            /** Services */
            services?: string[];
            /** Links */
            links: {
                [key: string]: string;
            };
            /** Has Cover */
            has_cover: boolean;
            /** Cover Url */
            cover_url?: string | null;
            /** Offerings */
            offerings: components["schemas"]["BookingPageOffering"][];
        };
        /**
         * BudgetUsage
         * @description Where this month's spend sits against the standing testing budget (P-1).
         *     ``fraction`` is None when no budget is configured.
         */
        BudgetUsage: {
            /** Fraction */
            fraction: number | null;
            /** Warning */
            warning: boolean;
        };
        /**
         * BusinessProfile
         * @description The editable profile, every field present.
         *
         *     The response the console reads and the type the frontend generates from, so
         *     each field is a plain string rather than an optional: a value that was never
         *     captured is the empty string, which is what the screens already render.
         */
        BusinessProfile: {
            /** Name */
            name: string;
            /** Hours */
            hours: string;
            /** Description */
            description: string;
            /** Business Contact */
            business_contact: string;
            /** Abn */
            abn: string;
            /** Gst */
            gst: string;
            /** Customer Voice Preset */
            customer_voice_preset: string;
            /** Customer Voice Custom Style */
            customer_voice_custom_style: string;
            /** Services */
            services: string[];
        };
        /**
         * Capabilities
         * @description The six independent switches the whole product reads.
         *
         *     ``extra="forbid"`` is what makes an unknown axis a 422 instead of a key that
         *     is stored and then ignored: the config is the source of truth for every
         *     later screen, so a typo in an axis name has to fail loudly at the door.
         */
        Capabilities: {
            /** Sell */
            sell: ("orders" | "bookings" | "quotes" | "products")[];
            /**
             * Schedule
             * @enum {string}
             */
            schedule: "none" | "asap" | "slot" | "window";
            /**
             * Stock
             * @enum {string}
             */
            stock: "none" | "flag" | "counted";
            /** Fulfillment */
            fulfillment: ("in_house" | "pickup" | "delivery" | "onsite" | "shipping")[];
            /**
             * Acceptance
             * @enum {string}
             */
            acceptance: "auto" | "owner" | "deposit";
            /**
             * Payment
             * @enum {string}
             */
            payment: "now" | "later" | "deposit";
        };
        /** CatalogItemResponse */
        CatalogItemResponse: {
            /**
             * Id
             * Format: uuid
             */
            id: string;
            /** Name */
            name: string;
            /** Description */
            description: string;
            /** Price Cents */
            price_cents: number | null;
            /** Active */
            active: boolean;
            /**
             * Updated At
             * Format: date-time
             */
            updated_at: string;
        };
        /** ChatRequest */
        ChatRequest: {
            /** Slug */
            slug: string;
            /** Conversation Id */
            conversation_id?: string | null;
            /** Message */
            message: string;
        };
        /** ChipSpec */
        ChipSpec: {
            /** Label */
            label: string;
            /** Value */
            value: string;
            /**
             * Dashed
             * @default false
             */
            dashed: boolean;
            /** Widget */
            widget?: ("text" | "chips" | "masked" | "cta" | "phone") | null;
        };
        /** ConversationCounts */
        ConversationCounts: {
            /** All */
            all: number;
            /** Needs You */
            needs_you: number;
            /** Unread */
            unread: number;
            /** Resolved */
            resolved: number;
        };
        /** ConversationDetail */
        ConversationDetail: {
            /**
             * Id
             * Format: uuid
             */
            id: string;
            /** Customer Ref */
            customer_ref: string | null;
            /** Customer Email */
            customer_email?: string | null;
            /** Channel */
            channel: string;
            /** Status */
            status: string;
            /**
             * Created At
             * Format: date-time
             */
            created_at: string;
            /** Pending Escalation Id */
            pending_escalation_id?: string | null;
            /** Resolved At */
            resolved_at?: string | null;
            /** Total Cost Usd */
            total_cost_usd: number;
            /** Messages */
            messages: components["schemas"]["MessageDetail"][];
        };
        /** ConversationListResponse */
        ConversationListResponse: {
            /** Items */
            items: components["schemas"]["ConversationSummary"][];
            /** Total */
            total: number;
            counts: components["schemas"]["ConversationCounts"];
        };
        /** ConversationSummary */
        ConversationSummary: {
            /**
             * Id
             * Format: uuid
             */
            id: string;
            /** Customer Ref */
            customer_ref: string | null;
            /** Status */
            status: string;
            /**
             * Created At
             * Format: date-time
             */
            created_at: string;
            /** Message Count */
            message_count: number;
            /**
             * Needs Attention
             * @default false
             */
            needs_attention: boolean;
            /**
             * Unread
             * @default false
             */
            unread: boolean;
            /** Pending Summary */
            pending_summary?: string | null;
            /** Pending Since */
            pending_since?: string | null;
            /** Last Message */
            last_message?: string | null;
            /** Last Activity At */
            last_activity_at?: string | null;
            /**
             * Handler
             * @default assistant
             */
            handler: string;
            /**
             * Waiting On Customer
             * @default false
             */
            waiting_on_customer: boolean;
            /** Resolved At */
            resolved_at?: string | null;
        };
        /** CorrectionPayload */
        CorrectionPayload: {
            /**
             * Field
             * @enum {string}
             */
            field: "owner_display_name" | "business_name" | "business_type" | "headcount" | "hours" | "services" | "contact" | "abn" | "gst" | "unresolved_name";
            /** Value */
            value: string;
            /**
             * Raw
             * @default
             */
            raw: string;
        };
        /** CostDashboard */
        CostDashboard: {
            /** Cost Today Usd */
            cost_today_usd: number;
            /** Cost Yesterday Usd */
            cost_yesterday_usd: number;
            /** Cost This Month Usd */
            cost_this_month_usd: number;
            /** Cost Prev Month Usd */
            cost_prev_month_usd: number;
            /** Avg Cost Per Conversation Usd */
            avg_cost_per_conversation_usd: number | null;
            /** Conversation Count */
            conversation_count: number;
            /** Escalated Conversation Count */
            escalated_conversation_count: number;
            /** Escalation Rate */
            escalation_rate: number | null;
            /** Daily Costs */
            daily_costs: components["schemas"]["DailyCost"][];
            /** Monthly Budget Usd */
            monthly_budget_usd: number;
            monthly_budget_used: components["schemas"]["BudgetUsage"];
        };
        /** DailyCost */
        DailyCost: {
            /**
             * Day
             * Format: date
             */
            day: string;
            /** Cost Usd */
            cost_usd: number;
        };
        /** DocumentResponse */
        DocumentResponse: {
            /**
             * Id
             * Format: uuid
             */
            id: string;
            /** Filename */
            filename: string;
            /** Doc Type */
            doc_type: string;
            /** Status */
            status: string;
            /** Error */
            error: string | null;
        };
        /** EscalationResponse */
        EscalationResponse: {
            /**
             * Id
             * Format: uuid
             */
            id: string;
            /**
             * Conversation Id
             * Format: uuid
             */
            conversation_id: string;
            /** Reason */
            reason: string;
            /** Summary */
            summary?: string | null;
            /** Status */
            status: string;
            /**
             * Created At
             * Format: date-time
             */
            created_at: string;
            /** Resolved At */
            resolved_at: string | null;
        };
        /** EvalCheck */
        EvalCheck: {
            /** Metric */
            metric: string;
            /** Value */
            value: number | null;
            /** Threshold */
            threshold: number;
            /** Passed */
            passed: boolean;
        };
        /** EvalDashboard */
        EvalDashboard: {
            /** Runs */
            runs: components["schemas"]["EvalRunSummary"][];
        };
        /** EvalRunSummary */
        EvalRunSummary: {
            /** Run Type */
            run_type: string;
            /**
             * Created At
             * Format: date-time
             */
            created_at: string;
            /** Git Sha */
            git_sha: string;
            /** Metrics */
            metrics: {
                [key: string]: unknown;
            };
            /** Checks */
            checks: components["schemas"]["EvalCheck"][];
            /** Passed */
            passed: boolean;
        };
        /** HTTPValidationError */
        HTTPValidationError: {
            /** Detail */
            detail?: components["schemas"]["ValidationError"][];
        };
        /**
         * HandoffRequest
         * @description The deterministic handoff body. No message - this is not a customer turn.
         *     ``conversation_id`` is optional so a handoff can be recorded before the
         *     customer types anything; the endpoint creates the conversation in that case
         *     and returns its id in the ``conversation`` event.
         */
        HandoffRequest: {
            /** Slug */
            slug: string;
            /** Conversation Id */
            conversation_id?: string | null;
        };
        /** HealthResponse */
        HealthResponse: {
            /** Status */
            status: string;
        };
        /** HumanReplyRequest */
        HumanReplyRequest: {
            /** Message */
            message: string;
        };
        /** InputSpec */
        InputSpec: {
            /**
             * Kind
             * @default text
             * @enum {string}
             */
            kind: "text" | "chips" | "masked" | "cta" | "phone";
            /**
             * Placeholder
             * @default
             */
            placeholder: string;
            /** Chips */
            chips?: components["schemas"]["ChipSpec"][];
            /** Mask */
            mask?: string | null;
            /** Cta Label */
            cta_label?: string | null;
            /** Prefix */
            prefix?: string | null;
            /**
             * Suggest Owner Email
             * @default false
             */
            suggest_owner_email: boolean;
        };
        /**
         * KnowledgeRecord
         * @description A document as the knowledge screen reads it - the row plus its sections.
         */
        KnowledgeRecord: {
            /**
             * Id
             * Format: uuid
             */
            id: string;
            /** Filename */
            filename: string;
            /** Doc Type */
            doc_type: string;
            /** Status */
            status: string;
            /** Error */
            error: string | null;
            /** Sections */
            sections: components["schemas"]["KnowledgeSection"][];
            /**
             * Offering Candidates
             * @default []
             */
            offering_candidates: components["schemas"]["PendingOffering-Output"][];
            /**
             * Extraction Status
             * @default pending
             * @enum {string}
             */
            extraction_status: "full" | "partial" | "failed" | "pending";
            /** Failure Stage */
            failure_stage?: ("structure" | "extract" | "embed") | null;
            /** Failure Retryable */
            failure_retryable?: boolean | null;
            /** Failed At */
            failed_at?: string | null;
        };
        /**
         * KnowledgeSection
         * @description One readable group in an owner's reviewed document.
         *
         *     Old documents used arbitrary headings. Reading them through this model gives
         *     them the structured shape without an eager data migration; their next save
         *     writes the normalized form back to ``documents.structured``.
         */
        KnowledgeSection: {
            /** Heading */
            heading: string;
            /** Body */
            body: string;
            /** Kind */
            kind?: ("business_overview" | "hours" | "location" | "other") | null;
        };
        /** LeadResponse */
        LeadResponse: {
            /**
             * Id
             * Format: uuid
             */
            id: string;
            /** Conversation Id */
            conversation_id: string | null;
            /** Source */
            source: string;
            /** Intent */
            intent: string;
            /** Customer Name */
            customer_name: string | null;
            /** Customer Email */
            customer_email: string | null;
            /** Customer Phone */
            customer_phone: string | null;
            /** Offering Id */
            offering_id: string | null;
            /** Preferred Start */
            preferred_start: string | null;
            /** Preferred End */
            preferred_end: string | null;
            /** Notes */
            notes: string;
            /** Status */
            status: string;
            /** Order Id */
            order_id: string | null;
            /**
             * Created At
             * Format: date-time
             */
            created_at: string;
            /**
             * Updated At
             * Format: date-time
             */
            updated_at: string;
        };
        /**
         * LinksUpdate
         * @description The four link slots. An empty string clears one; an absent key leaves it.
         */
        LinksUpdate: {
            /** Links */
            links?: {
                [key: string]: string;
            };
        };
        /** MessageDetail */
        MessageDetail: {
            /**
             * Id
             * Format: uuid
             */
            id: string;
            /** Role */
            role: string;
            /** Content */
            content: string;
            /** Agent Node */
            agent_node: string | null;
            /**
             * Created At
             * Format: date-time
             */
            created_at: string;
            /** Metadata */
            metadata: {
                [key: string]: unknown;
            };
            /** Cost Usd */
            cost_usd: number | null;
            /** Tool Calls */
            tool_calls: components["schemas"]["ToolCallDetail"][];
        };
        /**
         * OfferingCategoryCreate
         * @description An explicitly requested tenant category.
         */
        OfferingCategoryCreate: {
            /** Name */
            name: string;
        };
        /** OfferingCategoryMembershipResponse */
        OfferingCategoryMembershipResponse: {
            /**
             * Id
             * Format: uuid
             */
            id: string;
            /** Name */
            name: string;
            /** Position */
            position: number;
            /** Is Primary */
            is_primary: boolean;
        };
        /** OfferingCategoryResponse */
        OfferingCategoryResponse: {
            /**
             * Id
             * Format: uuid
             */
            id: string;
            /** Name */
            name: string;
            /** Normalized Key */
            normalized_key: string;
            /** Offering Count */
            offering_count: number;
        };
        /** OfferingCategoryUpdate */
        OfferingCategoryUpdate: {
            /** Name */
            name: string;
        };
        /** OfferingCreate */
        OfferingCreate: {
            /** Name */
            name: string;
            /**
             * Description
             * @default
             */
            description: string;
            /** Price Dollars */
            price_dollars?: number | string | null;
            /** Pricing Wording */
            pricing_wording?: string | null;
            /** Category Ids */
            category_ids?: string[];
            /** Primary Category Id */
            primary_category_id?: string | null;
        };
        /** OfferingMedia */
        OfferingMedia: {
            /**
             * Type
             * @enum {string}
             */
            type: "image" | "video";
            /**
             * Provider
             * @enum {string}
             */
            provider: "cloudinary" | "youtube" | "vimeo";
            /** Url */
            url: string;
            /** Poster Url */
            poster_url?: string | null;
        };
        /** OfferingMediaUrl */
        OfferingMediaUrl: {
            /** Url */
            url: string;
        };
        /** OfferingResponse */
        OfferingResponse: {
            /**
             * Id
             * Format: uuid
             */
            id: string;
            /** Name */
            name: string;
            /** Description */
            description: string;
            /** Price Cents */
            price_cents: number | null;
            /** Pricing Wording */
            pricing_wording?: string | null;
            /** Category */
            category?: string | null;
            /** Category Id */
            category_id?: string | null;
            /** Categories */
            categories?: components["schemas"]["OfferingCategoryMembershipResponse"][];
            media?: components["schemas"]["OfferingMedia"] | null;
        };
        /**
         * OfferingUpdate
         * @description A partial edit: an absent key means "leave this alone".
         *
         *     Only ``price_dollars`` reads an explicit null as a value - it clears the
         *     published price. ``name`` and ``description`` are ``not null`` columns, so
         *     a null for either is a 422 here rather than a constraint violation at the
         *     UPDATE; absence, not null, is how a field is left unchanged.
         */
        OfferingUpdate: {
            /** Name */
            name?: string | null;
            /** Description */
            description?: string | null;
            /** Price Dollars */
            price_dollars?: number | string | null;
            /** Pricing Wording */
            pricing_wording?: string | null;
            /** Category Ids */
            category_ids?: string[] | null;
            /** Primary Category Id */
            primary_category_id?: string | null;
        };
        /** OnboardingConfirmRequest */
        OnboardingConfirmRequest: {
            /** Slug */
            slug?: string | null;
        };
        /** OnboardingConfirmResponse */
        OnboardingConfirmResponse: {
            /**
             * Tenant Id
             * Format: uuid
             */
            tenant_id: string;
            /** Slug */
            slug: string;
        };
        /** OnboardingKnowledgeBatchDocument */
        OnboardingKnowledgeBatchDocument: {
            /**
             * Document Id
             * Format: uuid
             */
            document_id: string;
            /** Sections */
            sections?: components["schemas"]["KnowledgeSection"][];
        };
        /** OnboardingKnowledgeBatchFailure */
        OnboardingKnowledgeBatchFailure: {
            /**
             * Document Id
             * Format: uuid
             */
            document_id: string;
            /** Error */
            error: string;
        };
        /** OnboardingKnowledgeBatchRequest */
        OnboardingKnowledgeBatchRequest: {
            /** Documents */
            documents: components["schemas"]["OnboardingKnowledgeBatchDocument"][];
            /** Offerings */
            offerings?: components["schemas"]["PendingOffering-Input"][];
            /**
             * Accept Price Changes
             * @default false
             */
            accept_price_changes: boolean;
            /** Profile */
            profile?: {
                [key: string]: string;
            } | null;
        };
        /** OnboardingKnowledgeBatchResponse */
        OnboardingKnowledgeBatchResponse: {
            /** Published */
            published: string[];
            /** Failed */
            failed: components["schemas"]["OnboardingKnowledgeBatchFailure"][];
            /** Offering Candidates */
            offering_candidates: components["schemas"]["PendingOffering-Output"][];
        };
        /** OnboardingKnowledgeRequest */
        OnboardingKnowledgeRequest: {
            /** Sections */
            sections?: components["schemas"]["KnowledgeSection"][];
            /** Offerings */
            offerings?: components["schemas"]["PendingOffering-Input"][];
        };
        /** OnboardingKnowledgeResponse */
        OnboardingKnowledgeResponse: {
            record: components["schemas"]["KnowledgeRecord"];
            /** Offering Candidates */
            offering_candidates: components["schemas"]["PendingOffering-Output"][];
        };
        /** OnboardingMessageRequest */
        OnboardingMessageRequest: {
            /** Text */
            text?: string | null;
            selection?: components["schemas"]["SelectionPayload"] | null;
            /**
             * Resume
             * @default false
             */
            resume: boolean;
            correction?: components["schemas"]["CorrectionPayload"] | null;
            /** Idempotency Key */
            idempotency_key?: string | null;
        };
        /** OnboardingSourceUrlRequest */
        OnboardingSourceUrlRequest: {
            /** Url */
            url: string;
            /** Replace Document Id */
            replace_document_id?: string | null;
        };
        /** OnboardingSourceUrlResponse */
        OnboardingSourceUrlResponse: {
            state: components["schemas"]["OnboardingStateResponse"];
            document: components["schemas"]["KnowledgeRecord"] | null;
        };
        /** OnboardingStateResponse */
        OnboardingStateResponse: {
            /** Stage */
            stage: string;
            /** Prompt */
            prompt: string;
            /** Draft */
            draft: {
                [key: string]: unknown;
            };
            /** Completed */
            completed: boolean;
            /** History */
            history: {
                [key: string]: string;
            }[];
            input: components["schemas"]["InputSpec"] | null;
            /** Can Confirm */
            can_confirm: boolean;
            /** Suggested Slug */
            suggested_slug: string | null;
            /** Offering Candidates */
            offering_candidates: components["schemas"]["PendingOffering-Output"][];
            /** Paused Beat */
            paused_beat: string | null;
            /** Pending Confirmation */
            pending_confirmation?: {
                [key: string]: string;
            } | null;
            /** Skipped */
            skipped?: string[];
            /**
             * Revision
             * @default 0
             */
            revision: number;
            /** Missing Required */
            missing_required?: string[];
            selling_mode?: components["schemas"]["SellingModePayload"] | null;
        };
        /** OnboardingSuggestionsRequest */
        OnboardingSuggestionsRequest: {
            /** Candidates */
            candidates?: components["schemas"]["PendingOffering-Input"][];
        };
        /** OnboardingSuggestionsResponse */
        OnboardingSuggestionsResponse: {
            /** Count */
            count: number;
            /** Candidates */
            candidates: components["schemas"]["PendingOffering-Output"][];
        };
        /** OrderLineResponse */
        OrderLineResponse: {
            /**
             * Id
             * Format: uuid
             */
            id: string;
            /** Offering Id */
            offering_id: string | null;
            /** Name Snapshot */
            name_snapshot: string;
            /** Quantity */
            quantity: number;
            /** Unit Price Cents */
            unit_price_cents: number;
            /** Line Total Cents */
            line_total_cents: number;
            /** Line State */
            line_state: string;
            /** Modifiers */
            modifiers: {
                [key: string]: unknown;
            };
            /** Notes */
            notes: string;
        };
        /** OrderResponse */
        OrderResponse: {
            /**
             * Id
             * Format: uuid
             */
            id: string;
            /** Ref Code */
            ref_code: string;
            /** Kind */
            kind: string;
            /** Status */
            status: string;
            /** State */
            state: string;
            /** Customer Ref */
            customer_ref: string | null;
            /** Conversation Id */
            conversation_id: string | null;
            /** Lead Id */
            lead_id: string | null;
            /** Quote Id */
            quote_id: string | null;
            /** Fulfillment Mode */
            fulfillment_mode: string | null;
            /** Time Mode */
            time_mode: string | null;
            /** Promise At */
            promise_at: string | null;
            /** Starts At */
            starts_at: string | null;
            /** Ends At */
            ends_at: string | null;
            /** Timezone */
            timezone: string | null;
            /** Acceptance Mode */
            acceptance_mode: string;
            /** Total Cents */
            total_cents: number | null;
            /** Payment State */
            payment_state: string;
            /** Details */
            details: {
                [key: string]: unknown;
            };
            /**
             * Created At
             * Format: date-time
             */
            created_at: string;
            /**
             * Updated At
             * Format: date-time
             */
            updated_at: string;
            /** Accepted At */
            accepted_at: string | null;
            /** Confirmed At */
            confirmed_at: string | null;
            /** Completed At */
            completed_at: string | null;
            /** Cancelled At */
            cancelled_at: string | null;
            /** Lines */
            lines: components["schemas"]["OrderLineResponse"][];
            /** Payments */
            payments?: components["schemas"]["PaymentResponse"][];
        };
        /** OrderSummaryResponse */
        OrderSummaryResponse: {
            /**
             * Id
             * Format: uuid
             */
            id: string;
            /** Ref Code */
            ref_code: string;
            /** Kind */
            kind: string;
            /** Status */
            status: string;
            /** State */
            state: string;
            /** Customer Ref */
            customer_ref: string | null;
            /** Conversation Id */
            conversation_id: string | null;
            /** Lead Id */
            lead_id: string | null;
            /** Quote Id */
            quote_id: string | null;
            /** Fulfillment Mode */
            fulfillment_mode: string | null;
            /** Time Mode */
            time_mode: string | null;
            /** Promise At */
            promise_at: string | null;
            /** Starts At */
            starts_at: string | null;
            /** Ends At */
            ends_at: string | null;
            /** Timezone */
            timezone: string | null;
            /** Acceptance Mode */
            acceptance_mode: string;
            /** Total Cents */
            total_cents: number | null;
            /** Payment State */
            payment_state: string;
            /** Details */
            details: {
                [key: string]: unknown;
            };
            /**
             * Created At
             * Format: date-time
             */
            created_at: string;
            /**
             * Updated At
             * Format: date-time
             */
            updated_at: string;
            /** Accepted At */
            accepted_at: string | null;
            /** Confirmed At */
            confirmed_at: string | null;
            /** Completed At */
            completed_at: string | null;
            /** Cancelled At */
            cancelled_at: string | null;
        };
        /** PaymentResponse */
        PaymentResponse: {
            /**
             * Id
             * Format: uuid
             */
            id: string;
            /**
             * Order Id
             * Format: uuid
             */
            order_id: string;
            /** Order Ref */
            order_ref: string;
            /** Quote Id */
            quote_id: string | null;
            /** Kind */
            kind: string;
            /** Amount Cents */
            amount_cents: number;
            /** Currency */
            currency: string;
            /** State */
            state: string;
            /** Provider */
            provider: string;
            /** Provider Ref */
            provider_ref: string | null;
            /** Paid At */
            paid_at: string | null;
            /**
             * Created At
             * Format: date-time
             */
            created_at: string;
            /**
             * Updated At
             * Format: date-time
             */
            updated_at: string;
        };
        /**
         * PendingOffering
         * @description An offering waiting for owner review before it reaches the catalog.
         */
        "PendingOffering-Input": {
            /** Name */
            name: string;
            /**
             * Candidate Id
             * @default
             */
            candidate_id: string;
            /**
             * Description
             * @default
             */
            description: string;
            /** Price Cents */
            price_cents?: number | null;
            /**
             * Pricing Wording
             * @default
             */
            pricing_wording: string;
            /** Sources */
            sources?: ("owner" | "document")[];
            /** Source References */
            source_references?: components["schemas"]["SourceReference"][];
            /** Supporting Document Ids */
            supporting_document_ids?: string[];
            /**
             * Support State
             * @default supported
             * @enum {string}
             */
            support_state: "supported" | "orphaned";
            /**
             * Price Note
             * @default
             */
            price_note: string;
            /**
             * Needs Review
             * @default false
             */
            needs_review: boolean;
            /** Possible Matches */
            possible_matches?: string[];
            /** Price Options */
            price_options?: number[];
            /** Wording Options */
            wording_options?: string[];
            /**
             * Source Wording
             * @default
             */
            source_wording: string;
            /**
             * Proposed Category
             * @default
             */
            proposed_category: string;
            /** Category Ids */
            category_ids?: string[] | null;
            /** Primary Category Id */
            primary_category_id?: string | null;
            /**
             * Description Origin
             * @default none
             * @enum {string}
             */
            description_origin: "owner" | "document" | "generated" | "none";
            /**
             * Review Status
             * @default pending
             * @enum {string}
             */
            review_status: "pending" | "approved" | "rejected";
            /** Provenance */
            provenance?: {
                [key: string]: unknown;
            };
        };
        /**
         * PendingOffering
         * @description An offering waiting for owner review before it reaches the catalog.
         */
        "PendingOffering-Output": {
            /** Name */
            name: string;
            /**
             * Candidate Id
             * @default
             */
            candidate_id: string;
            /**
             * Description
             * @default
             */
            description: string;
            /** Price Cents */
            price_cents?: number | null;
            /**
             * Pricing Wording
             * @default
             */
            pricing_wording: string;
            /** Sources */
            sources?: ("owner" | "document")[];
            /** Source References */
            source_references?: components["schemas"]["SourceReference"][];
            /** Supporting Document Ids */
            supporting_document_ids?: string[];
            /**
             * Support State
             * @default supported
             * @enum {string}
             */
            support_state: "supported" | "orphaned";
            /**
             * Price Note
             * @default
             */
            price_note: string;
            /**
             * Needs Review
             * @default false
             */
            needs_review: boolean;
            /** Possible Matches */
            possible_matches?: string[];
            /** Price Options */
            price_options?: number[];
            /** Wording Options */
            wording_options?: string[];
            /**
             * Source Wording
             * @default
             */
            source_wording: string;
            /**
             * Proposed Category
             * @default
             */
            proposed_category: string;
            /** Category Ids */
            category_ids?: string[] | null;
            /** Primary Category Id */
            primary_category_id?: string | null;
            /**
             * Description Origin
             * @default none
             * @enum {string}
             */
            description_origin: "owner" | "document" | "generated" | "none";
            /**
             * Review Status
             * @default pending
             * @enum {string}
             */
            review_status: "pending" | "approved" | "rejected";
            /** Provenance */
            provenance?: {
                [key: string]: unknown;
            };
        };
        /** PlatformMetrics */
        PlatformMetrics: {
            /** Tenant Count */
            tenant_count: number;
            /** Total Cost Usd */
            total_cost_usd: number;
        };
        /** PricingRuleResponse */
        PricingRuleResponse: {
            /**
             * Id
             * Format: uuid
             */
            id: string;
            /** Code */
            code: string;
            /** Label */
            label: string;
            /** Unit Amount Cents */
            unit_amount_cents: number;
            /** Unit */
            unit: string;
            /** Active */
            active: boolean;
            /**
             * Updated At
             * Format: date-time
             */
            updated_at: string;
        };
        /** PricingRuleUpdate */
        PricingRuleUpdate: {
            /** Code */
            code?: string | null;
            /** Label */
            label?: string | null;
            /** Unit Amount Dollars */
            unit_amount_dollars?: number | string | null;
            /** Unit */
            unit?: string | null;
            /** Active */
            active?: boolean | null;
        };
        /**
         * ProfileUpdate
         * @description The post-go-live correctable profile: the business name, hours,
         *     description and contact, the ABN and its GST answer, services, and how the
         *     public assistant sounds.
         *
         *     Extra keys are refused rather than ignored: the rest of the profile is
         *     frozen at confirm, and a request that thought otherwise should hear so.
         */
        ProfileUpdate: {
            /** Name */
            name?: string | null;
            /** Hours */
            hours?: string | null;
            /** Description */
            description?: string | null;
            /** Business Contact */
            business_contact?: string | null;
            /** Abn */
            abn?: string | null;
            /** Gst */
            gst?: string | null;
            /** Services */
            services?: string[] | null;
            /** Customer Voice Preset */
            customer_voice_preset?: string | null;
            /** Customer Voice Custom Style */
            customer_voice_custom_style?: string | null;
        };
        /** PublicMessage */
        PublicMessage: {
            /**
             * Id
             * Format: uuid
             */
            id: string;
            /** Role */
            role: string;
            /** Content */
            content: string;
            /**
             * Created At
             * Format: date-time
             */
            created_at: string;
            /** Response */
            response?: {
                [key: string]: unknown;
            } | null;
        };
        /**
         * PublicOffering
         * @description One offering as a customer sees it.
         *
         *     ``price_cents`` is the owner's own typed figure, passed through untouched -
         *     the page formats it, nothing computes it. Null means the owner published no
         *     price, and the page shows none rather than inventing one.
         */
        PublicOffering: {
            /**
             * Id
             * Format: uuid
             */
            id: string;
            /** Name */
            name: string;
            /** Description */
            description: string;
            /** Price Cents */
            price_cents: number | null;
            /** Pricing Wording */
            pricing_wording?: string | null;
            /** Category */
            category?: string | null;
            /** Category Id */
            category_id?: string | null;
            /** Categories */
            categories?: components["schemas"]["PublicOfferingCategory"][];
            media?: components["schemas"]["OfferingMedia"] | null;
        };
        /** PublicOfferingCategory */
        PublicOfferingCategory: {
            /**
             * Id
             * Format: uuid
             */
            id: string;
            /** Name */
            name: string;
            /** Position */
            position: number;
            /** Is Primary */
            is_primary: boolean;
        };
        /**
         * PublicPaymentResponse
         * @description The pay page's whole view: no tenant id, no order id, no card data.
         */
        PublicPaymentResponse: {
            /** Business Name */
            business_name: string;
            /** Slug */
            slug: string;
            /** Order Ref */
            order_ref: string;
            /** Kind */
            kind: string;
            /** Amount Cents */
            amount_cents: number;
            /** Currency */
            currency: string;
            /** State */
            state: string;
            /** Paid At */
            paid_at: string | null;
        };
        /** RefundRequest */
        RefundRequest: {
            /** Amount Cents */
            amount_cents?: number | null;
        };
        /** ResolveConversationRequest */
        ResolveConversationRequest: {
            /** Message */
            message?: string | null;
        };
        /** ResolveRequest */
        ResolveRequest: {
            /** Message */
            message?: string | null;
        };
        /** SaveRecordRequest */
        SaveRecordRequest: {
            /**
             * Sections
             * @default []
             */
            sections: components["schemas"]["KnowledgeSection"][];
            /**
             * Offerings
             * @default []
             */
            offerings: components["schemas"]["PendingOffering-Input"][];
            /**
             * Accept Price Changes
             * @default false
             */
            accept_price_changes: boolean;
        };
        /** SelectionPayload */
        SelectionPayload: {
            /** Beat */
            beat: string;
            /** Values */
            values?: string[];
        };
        /**
         * SellingModeConfigResponse
         * @description ``config.ordering`` as stored, with its own read-back.
         */
        SellingModeConfigResponse: {
            /** Config */
            config?: {
                [key: string]: unknown;
            } | null;
            /** Summary */
            summary?: string | null;
        };
        /**
         * SellingModePayload
         * @description 32: the card the interview renders for the one selling-mode question.
         *
         *     ``candidates`` is what the card offers when the guess is not certain - the
         *     two that tied, or all four when there was no source. ``summary`` is
         *     server-rendered from the stored capabilities and labels, never assembled in
         *     the client.
         */
        SellingModePayload: {
            /** Mode */
            mode: string;
            /** Capabilities */
            capabilities: {
                [key: string]: unknown;
            };
            /** Labels */
            labels: {
                [key: string]: string;
            };
            /** Defaults */
            defaults?: {
                [key: string]: unknown;
            };
            /** Confidence */
            confidence: string;
            /** Candidates */
            candidates?: string[];
            /** Evidence */
            evidence?: string[];
            /** Summary */
            summary: string;
        };
        /**
         * SellingModeRequest
         * @description The confirmation and the correction, one body.
         *
         *     The vocabulary is pydantic's, so a mode that is not one of the four, an
         *     empty ``sell``, or an axis value outside its allowed set is a 422 at the
         *     door rather than a stored value every later screen has to defend against.
         *     Labels are the one tolerant field: they are stringified, unknown keys are
         *     dropped, and a missing key falls back to the neutral default. ``defaults``
         *     is the strict shape one level down - the key set is closed and every value
         *     is coerced to the type its key already has.
         */
        SellingModeRequest: {
            /**
             * Mode
             * @enum {string}
             */
            mode: "orders" | "bookings" | "quotes" | "products";
            capabilities: components["schemas"]["Capabilities"];
            /** Labels */
            labels?: {
                [key: string]: unknown;
            };
            /** Defaults */
            defaults?: {
                [key: string]: unknown;
            } | null;
        };
        /**
         * SellingModeSuggestionResponse
         * @description The inference, its evidence, and whatever is already stored.
         */
        SellingModeSuggestionResponse: {
            /** Mode */
            mode: string;
            /** Capabilities */
            capabilities: {
                [key: string]: unknown;
            };
            /** Labels */
            labels: {
                [key: string]: string;
            };
            /** Defaults */
            defaults?: {
                [key: string]: unknown;
            };
            /** Confidence */
            confidence: string;
            /** Candidates */
            candidates?: string[];
            /** Evidence */
            evidence?: string[];
            /** Summary */
            summary: string;
            /** Config */
            config?: {
                [key: string]: unknown;
            } | null;
        };
        /** SourceDetail */
        SourceDetail: {
            /** Text */
            text: string;
            /** Is Fallback */
            is_fallback: boolean;
        };
        /**
         * SourceReference
         * @description Verbatim evidence supporting a candidate field in its source.
         */
        SourceReference: {
            /** Block */
            block: string;
            /** Excerpt */
            excerpt: string;
            /** Supported Fields */
            supported_fields?: ("name" | "description" | "price")[];
        };
        /** StorefrontResponse */
        StorefrontResponse: {
            /** Name */
            name: string;
            /** Tagline */
            tagline: string | null;
            /** Business Type */
            business_type?: string | null;
            /** Hours */
            hours?: string | null;
            /** Services */
            services?: string[];
            /** Links */
            links: {
                [key: string]: string;
            };
            /** Offerings */
            offerings: components["schemas"]["PublicOffering"][];
            /** Has Cover */
            has_cover: boolean;
            /** Cover Url */
            cover_url?: string | null;
        };
        /** TenantMeResponse */
        TenantMeResponse: {
            /**
             * Tenant Id
             * Format: uuid
             */
            tenant_id: string;
            /** Slug */
            slug: string;
            /** Name */
            name: string;
            /** Brand */
            brand?: {
                [key: string]: unknown;
            };
            /** Ordering */
            ordering?: {
                [key: string]: unknown;
            };
        };
        /** TenantResolveResponse */
        TenantResolveResponse: {
            /**
             * Id
             * Format: uuid
             */
            id: string;
            /** Name */
            name: string;
            /** Status */
            status: string;
            /** Brand */
            brand: {
                [key: string]: unknown;
            };
            /** Customer */
            customer: {
                [key: string]: unknown;
            };
        };
        /**
         * TenantSignupRequest
         * @description Both fields absent is the login-in-chat provisioning shape - see the
         *     module docstring and ``controller.signup``.
         */
        TenantSignupRequest: {
            /** Slug */
            slug?: string | null;
            /** Name */
            name?: string | null;
        };
        /** TenantSignupResponse */
        TenantSignupResponse: {
            /**
             * Tenant Id
             * Format: uuid
             */
            tenant_id: string;
            /** Slug */
            slug: string;
        };
        /** TenantSummary */
        TenantSummary: {
            /**
             * Id
             * Format: uuid
             */
            id: string;
            /** Slug */
            slug: string;
            /** Name */
            name: string;
            /** Status */
            status: string;
            /**
             * Created At
             * Format: date-time
             */
            created_at: string;
            /** Conversation Count */
            conversation_count: number;
            /** Cost Usd */
            cost_usd: number;
        };
        /** ToolCallDetail */
        ToolCallDetail: {
            /**
             * Id
             * Format: uuid
             */
            id: string;
            /** Tool Name */
            tool_name: string;
            /** Arguments */
            arguments: {
                [key: string]: unknown;
            };
            /** Result */
            result: unknown;
            /** Success */
            success: boolean;
            /** Latency Ms */
            latency_ms: number | null;
        };
        /** UpdateTenantStatusRequest */
        UpdateTenantStatusRequest: {
            /** Status */
            status: string;
        };
        /** UrlIngestRequest */
        UrlIngestRequest: {
            /** Url */
            url: string;
        };
        /** ValidationError */
        ValidationError: {
            /** Location */
            loc: (string | number)[];
            /** Message */
            msg: string;
            /** Error Type */
            type: string;
            /** Input */
            input?: unknown;
            /** Context */
            ctx?: Record<string, never>;
        };
        /** ProblemDetails */
        ProblemDetails: {
            /**
             * Type
             * @default about:blank
             */
            type: string;
            /** Title */
            title: string;
            /** Status */
            status: number;
            /** Detail */
            detail: string;
            /** Instance */
            instance: string;
            /** Code */
            code: string;
            /** Request Id */
            request_id: string;
            /**
             * Errors
             * @default null
             */
            errors: components["schemas"]["ProblemError"][] | null;
        };
        /** ProblemError */
        ProblemError: {
            /** Pointer */
            pointer: string;
            /** Code */
            code: string;
            /** Detail */
            detail: string;
        };
    };
    responses: never;
    parameters: never;
    requestBodies: never;
    headers: never;
    pathItems: never;
}
export type $defs = Record<string, never>;
export interface operations {
    signup_api_tenants_post: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["TenantSignupRequest"];
            };
        };
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["TenantSignupResponse"];
                };
            };
            /** @description Validation failed */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": components["schemas"]["ProblemDetails"];
                };
            };
            /** @description Problem details error */
            default: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": components["schemas"]["ProblemDetails"];
                };
            };
        };
    };
    me_api_tenants_me_get: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["TenantMeResponse"];
                };
            };
            /** @description Problem details error */
            default: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": components["schemas"]["ProblemDetails"];
                };
            };
        };
    };
    ping_api_platform_ping_get: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": {
                        [key: string]: boolean;
                    };
                };
            };
            /** @description Problem details error */
            default: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": components["schemas"]["ProblemDetails"];
                };
            };
        };
    };
    get_metrics_api_platform_metrics_get: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["PlatformMetrics"];
                };
            };
            /** @description Problem details error */
            default: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": components["schemas"]["ProblemDetails"];
                };
            };
        };
    };
    list_tenants_api_platform_tenants_get: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["TenantSummary"][];
                };
            };
            /** @description Problem details error */
            default: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": components["schemas"]["ProblemDetails"];
                };
            };
        };
    };
    update_tenant_status_api_platform_tenants__tenant_id__patch: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                tenant_id: string;
            };
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["UpdateTenantStatusRequest"];
            };
        };
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["TenantSummary"];
                };
            };
            /** @description Validation failed */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": components["schemas"]["ProblemDetails"];
                };
            };
            /** @description Problem details error */
            default: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": components["schemas"]["ProblemDetails"];
                };
            };
        };
    };
    resolve_tenant_api_public_tenant__slug__get: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                slug: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["TenantResolveResponse"];
                };
            };
            /** @description Validation failed */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": components["schemas"]["ProblemDetails"];
                };
            };
            /** @description Problem details error */
            default: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": components["schemas"]["ProblemDetails"];
                };
            };
        };
    };
    get_public_payment_api_public_tenant__slug__payment__payment_id__get: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                slug: string;
                payment_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["PublicPaymentResponse"];
                };
            };
            /** @description Validation failed */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": components["schemas"]["ProblemDetails"];
                };
            };
            /** @description Problem details error */
            default: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": components["schemas"]["ProblemDetails"];
                };
            };
        };
    };
    storefront_api_public_tenant__slug__storefront_get: {
        parameters: {
            query?: {
                search?: string | null;
            };
            header?: never;
            path: {
                slug: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["StorefrontResponse"];
                };
            };
            /** @description Validation failed */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": components["schemas"]["ProblemDetails"];
                };
            };
            /** @description Problem details error */
            default: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": components["schemas"]["ProblemDetails"];
                };
            };
        };
    };
    cover_api_public_tenant__slug__cover_get: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                slug: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": unknown;
                };
            };
            /** @description Validation failed */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": components["schemas"]["ProblemDetails"];
                };
            };
            /** @description Problem details error */
            default: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": components["schemas"]["ProblemDetails"];
                };
            };
        };
    };
    get_state_api_onboarding_state_get: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["OnboardingStateResponse"];
                };
            };
            /** @description Problem details error */
            default: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": components["schemas"]["ProblemDetails"];
                };
            };
        };
    };
    get_selling_mode_suggestion_api_onboarding_selling_mode_suggestion_get: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["SellingModeSuggestionResponse"];
                };
            };
            /** @description Problem details error */
            default: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": components["schemas"]["ProblemDetails"];
                };
            };
        };
    };
    get_selling_mode_api_onboarding_selling_mode_get: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["SellingModeConfigResponse"];
                };
            };
            /** @description Problem details error */
            default: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": components["schemas"]["ProblemDetails"];
                };
            };
        };
    };
    post_selling_mode_api_onboarding_selling_mode_post: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["SellingModeRequest"];
            };
        };
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["OnboardingStateResponse"];
                };
            };
            /** @description Validation failed */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": components["schemas"]["ProblemDetails"];
                };
            };
            /** @description Problem details error */
            default: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": components["schemas"]["ProblemDetails"];
                };
            };
        };
    };
    get_suggestions_api_onboarding_suggestions_get: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["OnboardingSuggestionsResponse"];
                };
            };
            /** @description Problem details error */
            default: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": components["schemas"]["ProblemDetails"];
                };
            };
        };
    };
    put_suggestions_api_onboarding_suggestions_put: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["OnboardingSuggestionsRequest"];
            };
        };
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["OnboardingSuggestionsResponse"];
                };
            };
            /** @description Validation failed */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": components["schemas"]["ProblemDetails"];
                };
            };
            /** @description Problem details error */
            default: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": components["schemas"]["ProblemDetails"];
                };
            };
        };
    };
    save_onboarding_knowledge_batch_api_onboarding_knowledge_batch_put: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["OnboardingKnowledgeBatchRequest"];
            };
        };
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["OnboardingKnowledgeBatchResponse"];
                };
            };
            /** @description Validation failed */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": components["schemas"]["ProblemDetails"];
                };
            };
            /** @description Problem details error */
            default: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": components["schemas"]["ProblemDetails"];
                };
            };
        };
    };
    post_source_api_onboarding_source_post: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody: {
            content: {
                "multipart/form-data": components["schemas"]["Body_post_source_api_onboarding_source_post"];
            };
        };
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["OnboardingStateResponse"];
                };
            };
            /** @description Validation failed */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": components["schemas"]["ProblemDetails"];
                };
            };
            /** @description Problem details error */
            default: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": components["schemas"]["ProblemDetails"];
                };
            };
        };
    };
    post_source_url_api_onboarding_source_url_post: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["OnboardingSourceUrlRequest"];
            };
        };
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["OnboardingSourceUrlResponse"];
                };
            };
            /** @description Validation failed */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": components["schemas"]["ProblemDetails"];
                };
            };
            /** @description Problem details error */
            default: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": components["schemas"]["ProblemDetails"];
                };
            };
        };
    };
    save_onboarding_knowledge_api_onboarding_knowledge__document_id__put: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                document_id: string;
            };
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["OnboardingKnowledgeRequest"];
            };
        };
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["OnboardingKnowledgeResponse"];
                };
            };
            /** @description Validation failed */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": components["schemas"]["ProblemDetails"];
                };
            };
            /** @description Problem details error */
            default: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": components["schemas"]["ProblemDetails"];
                };
            };
        };
    };
    post_message_api_onboarding_message_post: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["OnboardingMessageRequest"];
            };
        };
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["OnboardingStateResponse"];
                };
            };
            /** @description Validation failed */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": components["schemas"]["ProblemDetails"];
                };
            };
            /** @description Problem details error */
            default: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": components["schemas"]["ProblemDetails"];
                };
            };
        };
    };
    post_message_stream_api_onboarding_message_stream_post: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["OnboardingMessageRequest"];
            };
        };
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": unknown;
                };
            };
            /** @description Validation failed */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": components["schemas"]["ProblemDetails"];
                };
            };
            /** @description Problem details error */
            default: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": components["schemas"]["ProblemDetails"];
                };
            };
        };
    };
    confirm_api_onboarding_confirm_post: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: {
            content: {
                "application/json": components["schemas"]["OnboardingConfirmRequest"] | null;
            };
        };
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["OnboardingConfirmResponse"];
                };
            };
            /** @description Validation failed */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": components["schemas"]["ProblemDetails"];
                };
            };
            /** @description Problem details error */
            default: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": components["schemas"]["ProblemDetails"];
                };
            };
        };
    };
    list_documents_api_knowledge_get: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["DocumentResponse"][];
                };
            };
            /** @description Problem details error */
            default: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": components["schemas"]["ProblemDetails"];
                };
            };
        };
    };
    upload_document_api_knowledge_upload_post: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody: {
            content: {
                "multipart/form-data": components["schemas"]["Body_upload_document_api_knowledge_upload_post"];
            };
        };
        responses: {
            /** @description Successful Response */
            201: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["DocumentResponse"];
                };
            };
            /** @description Validation failed */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": components["schemas"]["ProblemDetails"];
                };
            };
            /** @description Problem details error */
            default: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": components["schemas"]["ProblemDetails"];
                };
            };
        };
    };
    reprocess_document_api_knowledge__document_id__reprocess_post: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                document_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["DocumentResponse"];
                };
            };
            /** @description Validation failed */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": components["schemas"]["ProblemDetails"];
                };
            };
            /** @description Problem details error */
            default: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": components["schemas"]["ProblemDetails"];
                };
            };
        };
    };
    retry_draft_api_knowledge__document_id__retry_draft_post: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                document_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["KnowledgeRecord"];
                };
            };
            /** @description Validation failed */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": components["schemas"]["ProblemDetails"];
                };
            };
            /** @description Problem details error */
            default: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": components["schemas"]["ProblemDetails"];
                };
            };
        };
    };
    ingest_url_api_knowledge_urls_post: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["UrlIngestRequest"];
            };
        };
        responses: {
            /** @description Successful Response */
            201: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["DocumentResponse"];
                };
            };
            /** @description Validation failed */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": components["schemas"]["ProblemDetails"];
                };
            };
            /** @description Problem details error */
            default: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": components["schemas"]["ProblemDetails"];
                };
            };
        };
    };
    list_records_api_knowledge_records_get: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["KnowledgeRecord"][];
                };
            };
            /** @description Problem details error */
            default: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": components["schemas"]["ProblemDetails"];
                };
            };
        };
    };
    draft_from_upload_api_knowledge_drafts_upload_post: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody: {
            content: {
                "multipart/form-data": components["schemas"]["Body_draft_from_upload_api_knowledge_drafts_upload_post"];
            };
        };
        responses: {
            /** @description Successful Response */
            201: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["KnowledgeRecord"];
                };
            };
            /** @description Validation failed */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": components["schemas"]["ProblemDetails"];
                };
            };
            /** @description Problem details error */
            default: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": components["schemas"]["ProblemDetails"];
                };
            };
        };
    };
    draft_from_url_api_knowledge_drafts_url_post: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["UrlIngestRequest"];
            };
        };
        responses: {
            /** @description Successful Response */
            201: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["KnowledgeRecord"];
                };
            };
            /** @description Validation failed */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": components["schemas"]["ProblemDetails"];
                };
            };
            /** @description Problem details error */
            default: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": components["schemas"]["ProblemDetails"];
                };
            };
        };
    };
    get_record_api_knowledge_records__document_id__get: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                document_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["KnowledgeRecord"];
                };
            };
            /** @description Validation failed */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": components["schemas"]["ProblemDetails"];
                };
            };
            /** @description Problem details error */
            default: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": components["schemas"]["ProblemDetails"];
                };
            };
        };
    };
    save_record_api_knowledge_records__document_id__put: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                document_id: string;
            };
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["SaveRecordRequest"];
            };
        };
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["KnowledgeRecord"];
                };
            };
            /** @description Validation failed */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": components["schemas"]["ProblemDetails"];
                };
            };
            /** @description Problem details error */
            default: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": components["schemas"]["ProblemDetails"];
                };
            };
        };
    };
    delete_record_api_knowledge_records__document_id__delete: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                document_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            204: {
                headers: {
                    [name: string]: unknown;
                };
                content?: never;
            };
            /** @description Validation failed */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": components["schemas"]["ProblemDetails"];
                };
            };
            /** @description Problem details error */
            default: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": components["schemas"]["ProblemDetails"];
                };
            };
        };
    };
    get_source_detail_api_knowledge_records__document_id__source_get: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                document_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["SourceDetail"];
                };
            };
            /** @description Validation failed */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": components["schemas"]["ProblemDetails"];
                };
            };
            /** @description Problem details error */
            default: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": components["schemas"]["ProblemDetails"];
                };
            };
        };
    };
    get_booking_page_api_business_page_get: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["BookingPageResponse"];
                };
            };
            /** @description Problem details error */
            default: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": components["schemas"]["ProblemDetails"];
                };
            };
        };
    };
    patch_links_api_business_links_patch: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["LinksUpdate"];
            };
        };
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": {
                        [key: string]: string;
                    };
                };
            };
            /** @description Validation failed */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": components["schemas"]["ProblemDetails"];
                };
            };
            /** @description Problem details error */
            default: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": components["schemas"]["ProblemDetails"];
                };
            };
        };
    };
    list_offerings_api_business_offerings_get: {
        parameters: {
            query?: {
                search?: string | null;
            };
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["OfferingResponse"][];
                };
            };
            /** @description Validation failed */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": components["schemas"]["ProblemDetails"];
                };
            };
            /** @description Problem details error */
            default: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": components["schemas"]["ProblemDetails"];
                };
            };
        };
    };
    post_offering_api_business_offerings_post: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["OfferingCreate"];
            };
        };
        responses: {
            /** @description Successful Response */
            201: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["OfferingResponse"];
                };
            };
            /** @description Validation failed */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": components["schemas"]["ProblemDetails"];
                };
            };
            /** @description Problem details error */
            default: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": components["schemas"]["ProblemDetails"];
                };
            };
        };
    };
    list_offering_categories_api_business_offering_categories_get: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["OfferingCategoryResponse"][];
                };
            };
            /** @description Problem details error */
            default: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": components["schemas"]["ProblemDetails"];
                };
            };
        };
    };
    post_offering_category_api_business_offering_categories_post: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["OfferingCategoryCreate"];
            };
        };
        responses: {
            /** @description Successful Response */
            201: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["OfferingCategoryResponse"];
                };
            };
            /** @description Validation failed */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": components["schemas"]["ProblemDetails"];
                };
            };
            /** @description Problem details error */
            default: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": components["schemas"]["ProblemDetails"];
                };
            };
        };
    };
    remove_offering_category_api_business_offering_categories__category_id__delete: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                category_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            204: {
                headers: {
                    [name: string]: unknown;
                };
                content?: never;
            };
            /** @description Validation failed */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": components["schemas"]["ProblemDetails"];
                };
            };
            /** @description Problem details error */
            default: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": components["schemas"]["ProblemDetails"];
                };
            };
        };
    };
    patch_offering_category_api_business_offering_categories__category_id__patch: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                category_id: string;
            };
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["OfferingCategoryUpdate"];
            };
        };
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["OfferingCategoryResponse"];
                };
            };
            /** @description Validation failed */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": components["schemas"]["ProblemDetails"];
                };
            };
            /** @description Problem details error */
            default: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": components["schemas"]["ProblemDetails"];
                };
            };
        };
    };
    remove_offering_api_business_offerings__offering_id__delete: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                offering_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            204: {
                headers: {
                    [name: string]: unknown;
                };
                content?: never;
            };
            /** @description Validation failed */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": components["schemas"]["ProblemDetails"];
                };
            };
            /** @description Problem details error */
            default: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": components["schemas"]["ProblemDetails"];
                };
            };
        };
    };
    patch_offering_api_business_offerings__offering_id__patch: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                offering_id: string;
            };
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["OfferingUpdate"];
            };
        };
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["OfferingResponse"];
                };
            };
            /** @description Validation failed */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": components["schemas"]["ProblemDetails"];
                };
            };
            /** @description Problem details error */
            default: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": components["schemas"]["ProblemDetails"];
                };
            };
        };
    };
    get_profile_api_business_profile_get: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["BusinessProfile"];
                };
            };
            /** @description Problem details error */
            default: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": components["schemas"]["ProblemDetails"];
                };
            };
        };
    };
    patch_profile_api_business_profile_patch: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["ProfileUpdate"];
            };
        };
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["BusinessProfile"];
                };
            };
            /** @description Validation failed */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": components["schemas"]["ProblemDetails"];
                };
            };
            /** @description Problem details error */
            default: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": components["schemas"]["ProblemDetails"];
                };
            };
        };
    };
    get_cover_api_business_cover_get: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": unknown;
                };
            };
            /** @description Problem details error */
            default: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": components["schemas"]["ProblemDetails"];
                };
            };
        };
    };
    put_cover_api_business_cover_put: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody: {
            content: {
                "multipart/form-data": components["schemas"]["Body_put_cover_api_business_cover_put"];
            };
        };
        responses: {
            /** @description Successful Response */
            204: {
                headers: {
                    [name: string]: unknown;
                };
                content?: never;
            };
            /** @description Validation failed */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": components["schemas"]["ProblemDetails"];
                };
            };
            /** @description Problem details error */
            default: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": components["schemas"]["ProblemDetails"];
                };
            };
        };
    };
    delete_cover_api_business_cover_delete: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            204: {
                headers: {
                    [name: string]: unknown;
                };
                content?: never;
            };
            /** @description Problem details error */
            default: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": components["schemas"]["ProblemDetails"];
                };
            };
        };
    };
    upload_offering_media_api_business_offerings__offering_id__media_upload_put: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                offering_id: string;
            };
            cookie?: never;
        };
        requestBody: {
            content: {
                "multipart/form-data": components["schemas"]["Body_upload_offering_media_api_business_offerings__offering_id__media_upload_put"];
            };
        };
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["OfferingMedia"];
                };
            };
            /** @description Validation failed */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": components["schemas"]["ProblemDetails"];
                };
            };
            /** @description Problem details error */
            default: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": components["schemas"]["ProblemDetails"];
                };
            };
        };
    };
    set_offering_media_url_api_business_offerings__offering_id__media_url_put: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                offering_id: string;
            };
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["OfferingMediaUrl"];
            };
        };
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["OfferingMedia"];
                };
            };
            /** @description Validation failed */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": components["schemas"]["ProblemDetails"];
                };
            };
            /** @description Problem details error */
            default: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": components["schemas"]["ProblemDetails"];
                };
            };
        };
    };
    remove_offering_media_api_business_offerings__offering_id__media_delete: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                offering_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            204: {
                headers: {
                    [name: string]: unknown;
                };
                content?: never;
            };
            /** @description Validation failed */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": components["schemas"]["ProblemDetails"];
                };
            };
            /** @description Problem details error */
            default: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": components["schemas"]["ProblemDetails"];
                };
            };
        };
    };
    chat_api_chat_post: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["ChatRequest"];
            };
        };
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": unknown;
                };
            };
            /** @description Validation failed */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": components["schemas"]["ProblemDetails"];
                };
            };
            /** @description Problem details error */
            default: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": components["schemas"]["ProblemDetails"];
                };
            };
        };
    };
    handoff_api_chat_handoff_post: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["HandoffRequest"];
            };
        };
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": unknown;
                };
            };
            /** @description Validation failed */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": components["schemas"]["ProblemDetails"];
                };
            };
            /** @description Problem details error */
            default: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": components["schemas"]["ProblemDetails"];
                };
            };
        };
    };
    get_conversation_messages_api_chat__conversation_id__messages_get: {
        parameters: {
            query: {
                slug: string;
                after?: string | null;
                limit?: number;
            };
            header?: never;
            path: {
                conversation_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["PublicMessage"][];
                };
            };
            /** @description Validation failed */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": components["schemas"]["ProblemDetails"];
                };
            };
            /** @description Problem details error */
            default: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": components["schemas"]["ProblemDetails"];
                };
            };
        };
    };
    list_conversations_api_conversations_get: {
        parameters: {
            query?: {
                status?: ("open" | "human" | "escalated" | "closed") | null;
                filter?: "all" | "needs_you" | "unread" | "resolved";
                q?: string | null;
                limit?: number;
                offset?: number;
            };
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ConversationListResponse"];
                };
            };
            /** @description Validation failed */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": components["schemas"]["ProblemDetails"];
                };
            };
            /** @description Problem details error */
            default: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": components["schemas"]["ProblemDetails"];
                };
            };
        };
    };
    get_conversation_api_conversations__conversation_id__get: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                conversation_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ConversationDetail"];
                };
            };
            /** @description Validation failed */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": components["schemas"]["ProblemDetails"];
                };
            };
            /** @description Problem details error */
            default: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": components["schemas"]["ProblemDetails"];
                };
            };
        };
    };
    delete_conversation_api_conversations__conversation_id__delete: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                conversation_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            204: {
                headers: {
                    [name: string]: unknown;
                };
                content?: never;
            };
            /** @description Validation failed */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": components["schemas"]["ProblemDetails"];
                };
            };
            /** @description Problem details error */
            default: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": components["schemas"]["ProblemDetails"];
                };
            };
        };
    };
    resolve_conversation_api_conversations__conversation_id__resolve_post: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                conversation_id: string;
            };
            cookie?: never;
        };
        requestBody?: {
            content: {
                "application/json": components["schemas"]["ResolveConversationRequest"] | null;
            };
        };
        responses: {
            /** @description Successful Response */
            204: {
                headers: {
                    [name: string]: unknown;
                };
                content?: never;
            };
            /** @description Validation failed */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": components["schemas"]["ProblemDetails"];
                };
            };
            /** @description Problem details error */
            default: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": components["schemas"]["ProblemDetails"];
                };
            };
        };
    };
    mark_conversation_read_api_conversations__conversation_id__read_post: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                conversation_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            204: {
                headers: {
                    [name: string]: unknown;
                };
                content?: never;
            };
            /** @description Validation failed */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": components["schemas"]["ProblemDetails"];
                };
            };
            /** @description Problem details error */
            default: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": components["schemas"]["ProblemDetails"];
                };
            };
        };
    };
    take_over_conversation_api_conversations__conversation_id__takeover_post: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                conversation_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            204: {
                headers: {
                    [name: string]: unknown;
                };
                content?: never;
            };
            /** @description Validation failed */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": components["schemas"]["ProblemDetails"];
                };
            };
            /** @description Problem details error */
            default: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": components["schemas"]["ProblemDetails"];
                };
            };
        };
    };
    hand_back_conversation_api_conversations__conversation_id__handback_post: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                conversation_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            204: {
                headers: {
                    [name: string]: unknown;
                };
                content?: never;
            };
            /** @description Validation failed */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": components["schemas"]["ProblemDetails"];
                };
            };
            /** @description Problem details error */
            default: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": components["schemas"]["ProblemDetails"];
                };
            };
        };
    };
    reply_as_human_api_conversations__conversation_id__reply_post: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                conversation_id: string;
            };
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["HumanReplyRequest"];
            };
        };
        responses: {
            /** @description Successful Response */
            204: {
                headers: {
                    [name: string]: unknown;
                };
                content?: never;
            };
            /** @description Validation failed */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": components["schemas"]["ProblemDetails"];
                };
            };
            /** @description Problem details error */
            default: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": components["schemas"]["ProblemDetails"];
                };
            };
        };
    };
    list_escalations_api_escalations_get: {
        parameters: {
            query?: {
                limit?: number;
                offset?: number;
            };
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["EscalationResponse"][];
                };
            };
            /** @description Validation failed */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": components["schemas"]["ProblemDetails"];
                };
            };
            /** @description Problem details error */
            default: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": components["schemas"]["ProblemDetails"];
                };
            };
        };
    };
    claim_escalation_api_escalations__escalation_id__claim_post: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                escalation_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["EscalationResponse"];
                };
            };
            /** @description Validation failed */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": components["schemas"]["ProblemDetails"];
                };
            };
            /** @description Problem details error */
            default: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": components["schemas"]["ProblemDetails"];
                };
            };
        };
    };
    resolve_escalation_api_escalations__escalation_id__resolve_post: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                escalation_id: string;
            };
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["ResolveRequest"];
            };
        };
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["EscalationResponse"];
                };
            };
            /** @description Validation failed */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": components["schemas"]["ProblemDetails"];
                };
            };
            /** @description Problem details error */
            default: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": components["schemas"]["ProblemDetails"];
                };
            };
        };
    };
    list_pricing_rules_api_pricing_rules_get: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["PricingRuleResponse"][];
                };
            };
            /** @description Problem details error */
            default: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": components["schemas"]["ProblemDetails"];
                };
            };
        };
    };
    update_pricing_rule_api_pricing_rules__rule_id__patch: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                rule_id: string;
            };
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["PricingRuleUpdate"];
            };
        };
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["PricingRuleResponse"];
                };
            };
            /** @description Validation failed */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": components["schemas"]["ProblemDetails"];
                };
            };
            /** @description Problem details error */
            default: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": components["schemas"]["ProblemDetails"];
                };
            };
        };
    };
    list_catalog_items_api_pricing_catalog_get: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["CatalogItemResponse"][];
                };
            };
            /** @description Problem details error */
            default: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": components["schemas"]["ProblemDetails"];
                };
            };
        };
    };
    get_cost_dashboard_api_dashboards_costs_get: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["CostDashboard"];
                };
            };
            /** @description Problem details error */
            default: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": components["schemas"]["ProblemDetails"];
                };
            };
        };
    };
    get_eval_dashboard_api_dashboards_evals_get: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["EvalDashboard"];
                };
            };
            /** @description Problem details error */
            default: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": components["schemas"]["ProblemDetails"];
                };
            };
        };
    };
    list_orders_api_orders_get: {
        parameters: {
            query?: {
                state?: string | null;
                from?: string | null;
                to?: string | null;
                limit?: number;
            };
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["OrderSummaryResponse"][];
                };
            };
            /** @description Validation failed */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": components["schemas"]["ProblemDetails"];
                };
            };
            /** @description Problem details error */
            default: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": components["schemas"]["ProblemDetails"];
                };
            };
        };
    };
    get_order_api_orders__order_id__get: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                order_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["OrderResponse"];
                };
            };
            /** @description Validation failed */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": components["schemas"]["ProblemDetails"];
                };
            };
            /** @description Problem details error */
            default: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": components["schemas"]["ProblemDetails"];
                };
            };
        };
    };
    mark_order_paid_api_orders__order_id__mark_paid_post: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                order_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["OrderResponse"];
                };
            };
            /** @description Validation failed */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": components["schemas"]["ProblemDetails"];
                };
            };
            /** @description Problem details error */
            default: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": components["schemas"]["ProblemDetails"];
                };
            };
        };
    };
    accept_order_api_orders__order_id__accept_post: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                order_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["OrderResponse"];
                };
            };
            /** @description Validation failed */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": components["schemas"]["ProblemDetails"];
                };
            };
            /** @description Problem details error */
            default: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": components["schemas"]["ProblemDetails"];
                };
            };
        };
    };
    decline_order_api_orders__order_id__decline_post: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                order_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["OrderResponse"];
                };
            };
            /** @description Validation failed */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": components["schemas"]["ProblemDetails"];
                };
            };
            /** @description Problem details error */
            default: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": components["schemas"]["ProblemDetails"];
                };
            };
        };
    };
    ready_order_api_orders__order_id__ready_post: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                order_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["OrderResponse"];
                };
            };
            /** @description Validation failed */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": components["schemas"]["ProblemDetails"];
                };
            };
            /** @description Problem details error */
            default: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": components["schemas"]["ProblemDetails"];
                };
            };
        };
    };
    fulfill_order_api_orders__order_id__fulfill_post: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                order_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["OrderResponse"];
                };
            };
            /** @description Validation failed */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": components["schemas"]["ProblemDetails"];
                };
            };
            /** @description Problem details error */
            default: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": components["schemas"]["ProblemDetails"];
                };
            };
        };
    };
    complete_order_api_orders__order_id__complete_post: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                order_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["OrderResponse"];
                };
            };
            /** @description Validation failed */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": components["schemas"]["ProblemDetails"];
                };
            };
            /** @description Problem details error */
            default: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": components["schemas"]["ProblemDetails"];
                };
            };
        };
    };
    cancel_order_api_orders__order_id__cancel_post: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                order_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["OrderResponse"];
                };
            };
            /** @description Validation failed */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": components["schemas"]["ProblemDetails"];
                };
            };
            /** @description Problem details error */
            default: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": components["schemas"]["ProblemDetails"];
                };
            };
        };
    };
    no_show_order_api_orders__order_id__no_show_post: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                order_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["OrderResponse"];
                };
            };
            /** @description Validation failed */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": components["schemas"]["ProblemDetails"];
                };
            };
            /** @description Problem details error */
            default: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": components["schemas"]["ProblemDetails"];
                };
            };
        };
    };
    list_payments_api_payments_get: {
        parameters: {
            query?: {
                state?: ("due" | "processing" | "paid" | "failed" | "refunded") | null;
            };
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["PaymentResponse"][];
                };
            };
            /** @description Validation failed */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": components["schemas"]["ProblemDetails"];
                };
            };
            /** @description Problem details error */
            default: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": components["schemas"]["ProblemDetails"];
                };
            };
        };
    };
    mark_payment_paid_api_payments__payment_id__mark_paid_post: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                payment_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["PaymentResponse"];
                };
            };
            /** @description Validation failed */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": components["schemas"]["ProblemDetails"];
                };
            };
            /** @description Problem details error */
            default: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": components["schemas"]["ProblemDetails"];
                };
            };
        };
    };
    refund_payment_api_payments__payment_id__refund_post: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                payment_id: string;
            };
            cookie?: never;
        };
        requestBody?: {
            content: {
                "application/json": components["schemas"]["RefundRequest"] | null;
            };
        };
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["PaymentResponse"];
                };
            };
            /** @description Validation failed */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": components["schemas"]["ProblemDetails"];
                };
            };
            /** @description Problem details error */
            default: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": components["schemas"]["ProblemDetails"];
                };
            };
        };
    };
    list_leads_api_leads_get: {
        parameters: {
            query?: {
                status?: string | null;
                limit?: number;
            };
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["LeadResponse"][];
                };
            };
            /** @description Validation failed */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": components["schemas"]["ProblemDetails"];
                };
            };
            /** @description Problem details error */
            default: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": components["schemas"]["ProblemDetails"];
                };
            };
        };
    };
    get_schedule_api_schedule_get: {
        parameters: {
            query?: {
                from?: string | null;
                to?: string | null;
            };
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["OrderSummaryResponse"][];
                };
            };
            /** @description Validation failed */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": components["schemas"]["ProblemDetails"];
                };
            };
            /** @description Problem details error */
            default: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": components["schemas"]["ProblemDetails"];
                };
            };
        };
    };
    create_availability_exception_api_availability_exceptions_post: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["AvailabilityExceptionCreate"];
            };
        };
        responses: {
            /** @description Successful Response */
            201: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["AvailabilityExceptionResponse"];
                };
            };
            /** @description Validation failed */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": components["schemas"]["ProblemDetails"];
                };
            };
            /** @description Problem details error */
            default: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": components["schemas"]["ProblemDetails"];
                };
            };
        };
    };
    health_health_get: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HealthResponse"];
                };
            };
            /** @description Problem details error */
            default: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": components["schemas"]["ProblemDetails"];
                };
            };
        };
    };
}
