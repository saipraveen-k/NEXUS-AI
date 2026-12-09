# Appendix I — Test Evidence Catalog

This appendix lists every automated test by file, as collected on 2026-12-08. Chapter 33 describes the test strategy.

_Generated from the code on 2026-12-08. Base commit `9728c4e feat: Integrate Google Gemini AI provider and update related components` plus the uncommitted working tree._

**API:** 341 pytest tests in 43 files, collected with `RUN_INTEGRATION_TESTS=1 pytest --collect-only`; the full suite passed on 2026-12-08 (341 passed). Integration tests run against real PostgreSQL and Redis.

**Web:** 152 Vitest tests in 25 files; **shared-types:** 43 tests in 11 files (both passed on 2026-12-08).

## `apps/api/tests/integration/test_account.py` (7)

- `test_registration_sends_a_single_use_verification_link`
- `test_expired_link_is_refused`
- `test_password_reset_signs_out_everywhere`
- `test_forgot_password_is_rate_limited`
- `test_change_password_keeps_this_device_only`
- `test_invitations_can_require_a_verified_email`
- `test_options_report_email_delivery_honestly`

## `apps/api/tests/integration/test_admin_tools.py` (2)

- `test_people_see_and_sign_out_their_own_devices`
- `test_admins_export_the_audit_log_as_csv`

## `apps/api/tests/integration/test_agents.py` (11)

- `test_catalog_lists_models_tools_templates`
- `test_add_template_creates_version_one_and_audits`
- `test_versions_are_append_only`
- `test_invalid_configuration_rejected`
- `test_disable_and_enable_are_audited`
- `test_test_run_calls_provider_with_platform_rules_and_records_usage`
- `test_test_run_without_claude_key_is_honest`
- `test_test_runs_are_rate_limited_per_org`
- `test_members_can_view_but_not_configure_or_run`
- `test_agents_are_isolated_between_organizations`
- `test_rls_makes_versions_immutable_and_scoped`

## `apps/api/tests/integration/test_approvals.py` (10)

- `test_external_action_becomes_pending_approval`
- `test_approving_exact_payload_executes_once_with_signature`
- `test_mismatched_hash_never_executes`
- `test_expired_requests_cannot_be_approved`
- `test_rejection_is_final`
- `test_failed_delivery_is_recorded`
- `test_only_admins_decide_and_tenants_are_isolated`
- `test_database_forbids_payload_edits_even_for_admins`
- `test_level_1_follows_organization_policy`
- `test_webhook_management`

## `apps/api/tests/integration/test_auth.py` (11)

- `test_register_sets_httponly_cookies_and_returns_profile`
- `test_register_rejects_duplicate_email_and_weak_password`
- `test_password_is_stored_as_argon2_hash`
- `test_login_errors_are_generic`
- `test_login_rate_limited_per_email`
- `test_logout_revokes_session_server_side`
- `test_refresh_rotates_and_detects_reuse`
- `test_refresh_without_cookie_is_unauthorized`
- `test_expired_and_foreign_tokens_rejected`
- `test_cookie_authenticated_write_requires_trusted_origin`
- `test_registration_can_be_disabled`

## `apps/api/tests/integration/test_connections.py` (5)

- `test_status_is_honest_about_configuration`
- `test_google_connect_flow_uses_pkce_state_and_encrypted_tokens`
- `test_agent_reads_gmail_and_sending_waits_for_approval`
- `test_revoked_grant_is_reported_and_needs_reconnect`
- `test_slack_post_needs_approval_and_disconnect_revokes`

## `apps/api/tests/integration/test_crm_knowledge.py` (12)

- `test_contacts_crud_and_permissions`
- `test_organization_isolation`
- `test_interactions_are_append_only`
- `test_deals_and_pipeline_totals`
- `test_empty_pipeline_has_no_win_rate`
- `test_referrals_and_summary`
- `test_follow_ups`
- `test_knowledge_documents_and_search`
- `test_knowledge_uploads`
- `test_agent_reads_crm_and_knowledge`
- `test_agent_writes_need_approval_and_are_marked`
- `test_knowledge_search_falls_back_to_any_word`

## `apps/api/tests/integration/test_exchange_rates.py` (2)

- `test_totals_convert_only_with_recorded_rates`
- `test_rate_rules_and_permissions`

## `apps/api/tests/integration/test_executive.py` (4)

- `test_overview_combines_exact_figures_and_rule_based_risks`
- `test_report_is_written_from_a_hashed_snapshot_and_flags_unverified_numbers`
- `test_report_permissions_isolation_and_configuration`
- `test_executive_agent_reads_the_overview`

## `apps/api/tests/integration/test_finance.py` (8)

- `test_transactions_and_summary_are_exact`
- `test_voids_are_admin_only_and_append_only`
- `test_csv_import_preview_commit_and_duplicates`
- `test_csv_import_is_all_or_nothing`
- `test_budgets_against_actuals`
- `test_invoice_lifecycle_and_payment`
- `test_finance_is_isolated_per_organization`
- `test_finance_agent_reads_exact_figures`

## `apps/api/tests/integration/test_hardening.py` (5)

- `test_jwt_secret_rotation_keeps_current_sessions_until_removed`
- `test_previous_secret_placeholders_are_refused_outside_development`
- `test_rotate_credentials_re_encrypts_with_the_new_key`
- `test_security_headers`
- `test_api_rate_limit_is_per_caller`

## `apps/api/tests/integration/test_imports.py` (8)

- `test_hubspot_connect_reads_the_portal`
- `test_hubspot_import_adds_links_and_never_overwrites`
- `test_failed_import_changes_nothing_and_is_recorded`
- `test_imports_are_admin_only_and_org_scoped`
- `test_quickbooks_connect_needs_the_company_id`
- `test_quickbooks_import_is_exact_append_only_and_idempotent`
- `test_quickbooks_period_is_checked`
- `test_rotated_refresh_tokens_are_kept`

## `apps/api/tests/integration/test_inbound_triggers.py` (8)

- `test_trigger_config_is_validated`
- `test_new_email_starts_one_run_each_and_only_once`
- `test_match_filter_and_paused_workflows`
- `test_slack_channel_messages_skip_bots`
- `test_runs_per_poll_are_capped_without_losing_messages`
- `test_provider_errors_are_shown_and_nothing_is_skipped`
- `test_creator_who_lost_access_stops_the_trigger`
- `test_outlook_inbox_starts_runs`

## `apps/api/tests/integration/test_industry_packs.py` (2)

- `test_apply_a_pack_then_apply_it_again`
- `test_pack_checks_the_plan_first_and_needs_an_admin`

## `apps/api/tests/integration/test_infrastructure.py` (1)

- `test_readiness_against_real_services`

## `apps/api/tests/integration/test_marketing.py` (7)

- `test_campaigns_and_permissions`
- `test_review_is_bound_to_the_approved_content`
- `test_database_refuses_approval_for_changed_content`
- `test_cancel_and_delete`
- `test_calendar_results_and_overview`
- `test_marketing_is_isolated_per_organization`
- `test_marketing_agent_reads_and_drafts_with_approval`

## `apps/api/tests/integration/test_mfa.py` (8)

- `test_setup_needs_password_and_a_confirming_code`
- `test_sign_in_asks_for_a_code_and_rejects_replays`
- `test_wrong_codes_are_rate_limited_per_attempt`
- `test_expired_challenge_is_refused`
- `test_recovery_codes_work_once_and_can_be_replaced`
- `test_turning_it_off_needs_password_and_code`
- `test_password_change_cancels_half_finished_sign_ins`
- `test_organizations_can_require_two_factor`

## `apps/api/tests/integration/test_microsoft.py` (5)

- `test_connect_flow_uses_pkce_and_offline_access`
- `test_partial_consent_is_reported`
- `test_agent_reads_outlook_and_writes_wait_for_approval`
- `test_send_is_idempotent_per_approval`
- `test_revoked_grant_needs_reconnect`

## `apps/api/tests/integration/test_operations.py` (4)

- `test_measures_workflows_tasks_and_steps`
- `test_backlog_and_findings_state_their_evidence`
- `test_operations_is_isolated_and_readable_by_viewers`
- `test_operations_agent_reads_measurements`

## `apps/api/tests/integration/test_plans.py` (6)

- `test_usage_reports_plan_limits_and_real_counts`
- `test_limits_are_enforced_on_create`
- `test_monthly_token_limit_stops_new_model_work`
- `test_queued_work_stops_at_the_token_limit`
- `test_only_an_operator_changes_the_plan`
- `test_month_bounds_roll_over_the_year`

## `apps/api/tests/integration/test_runtime.py` (14)

- `test_simple_answer_end_to_end`
- `test_allowlisted_tool_runs_and_result_returns_to_model`
- `test_tool_outside_allowlist_is_denied`
- `test_supervisor_delegates_to_specialist`
- `test_step_limit_stops_runaway_agents`
- `test_token_budget_is_enforced`
- `test_cancelling_a_running_task_stops_before_next_step`
- `test_cancelling_a_queued_task_means_it_never_runs`
- `test_follow_up_carries_conversation_history`
- `test_provider_failure_fails_task_and_retry_requeues`
- `test_expired_leases_are_reaped`
- `test_submission_rules`
- `test_tasks_and_runs_are_isolated`
- `test_other_members_cannot_write_execution_records`

## `apps/api/tests/integration/test_sync_schedules.py` (3)

- `test_scheduled_hubspot_import_runs_once_when_due`
- `test_scheduled_quickbooks_import_uses_the_lookback`
- `test_failures_are_shown_and_a_demoted_admin_stops_the_schedule`

## `apps/api/tests/integration/test_team.py` (4)

- `test_invitation_lifecycle`
- `test_invitation_rules`
- `test_role_changes_and_owner_protection`
- `test_activity_and_usage_reflect_recorded_runs`

## `apps/api/tests/integration/test_tenancy.py` (16)

- `test_creator_becomes_owner_and_sees_only_own_orgs`
- `test_cross_tenant_access_returns_404[GET-/api/v1/organizations/{id}-None]`
- `test_cross_tenant_access_returns_404[GET-/api/v1/organizations/{id}/members-None]`
- `test_cross_tenant_access_returns_404[PATCH-/api/v1/organizations/{id}-body2]`
- `test_cross_tenant_audit_log_access_denied`
- `test_org_rename_unchanged_after_cross_tenant_attempt`
- `test_rbac_member_reads_but_cannot_administer`
- `test_admin_can_rename_and_change_is_audited`
- `test_slugs_are_unique_and_explicit_conflicts_rejected`
- `test_audit_log_pagination`
- `test_missing_or_malformed_org_header`
- `test_rls_scopes_every_tenant_table`
- `test_rls_without_user_context_sees_nothing`
- `test_rls_blocks_cross_tenant_writes`
- `test_audit_log_is_append_only_for_app_role`
- `test_app_role_cannot_read_credentials_or_sessions`

## `apps/api/tests/integration/test_workflows.py` (5)

- `test_definitions_validation_and_permissions`
- `test_run_chains_steps_with_conditions`
- `test_failure_cancellation_and_lost_access`
- `test_schedule_starts_due_runs_without_overlap`
- `test_event_webhook`

## `apps/api/tests/unit/test_agents_and_tools.py` (32)

- `test_default_model_is_in_catalog_and_temperature_unsupported`
- `test_cost_estimate`
- `test_valid_config_normalises_tools`
- `test_invalid_configs_rejected[overrides0-not available]`
- `test_invalid_configs_rejected[overrides1-Input should be]`
- `test_invalid_configs_rejected[overrides2-does not support temperature]`
- `test_invalid_configs_rejected[overrides3-Unknown tools]`
- `test_invalid_configs_rejected[overrides4-at least 20]`
- `test_invalid_configs_rejected[overrides5-less than or equal to 50]`
- `test_invalid_configs_rejected[overrides6-Extra inputs]`
- `test_icon_allowlist`
- `test_all_ten_specified_agents_have_templates`
- `test_every_template_is_a_valid_configuration[supervisor]`
- `test_every_template_is_a_valid_configuration[research]`
- `test_every_template_is_a_valid_configuration[sales]`
- `test_every_template_is_a_valid_configuration[customer_success]`
- `test_every_template_is_a_valid_configuration[marketing]`
- `test_every_template_is_a_valid_configuration[finance]`
- `test_every_template_is_a_valid_configuration[operations]`
- `test_every_template_is_a_valid_configuration[executive]`
- `test_every_template_is_a_valid_configuration[knowledge]`
- `test_every_template_is_a_valid_configuration[compliance]`
- `test_system_prompt_puts_platform_rules_before_org_instructions`
- `test_registry_rejects_incomplete_or_duplicate_tools`
- `test_provider_definitions`
- `test_action_policy[web.search-allowed0-False-allow]`
- `test_action_policy[web.search-allowed1-False-deny]`
- `test_action_policy[unknown.tool-allowed2-False-deny]`
- `test_action_policy[crm.update_note-allowed3-False-require_approval]`
- `test_action_policy[crm.update_note-allowed4-True-allow]`
- `test_action_policy[email.send-allowed5-False-require_approval]`
- `test_action_policy[email.send-allowed6-True-require_approval]`

## `apps/api/tests/unit/test_ai_provider.py` (12)

- `test_request_shape_for_opus_uses_effort_and_refusal_fallbacks`
- `test_haiku_has_no_server_side_fallback`
- `test_temperature_is_dropped_for_models_that_reject_it`
- `test_fallback_and_refusal_are_reported`
- `test_max_tokens_stop_is_flagged`
- `test_errors_map_to_safe_messages[401-authentication_error-provider_auth_failed]`
- `test_errors_map_to_safe_messages[403-permission_error-provider_permission_denied]`
- `test_errors_map_to_safe_messages[400-invalid_request_error-provider_bad_request]`
- `test_exhausted_credits_say_so_instead_of_blaming_the_agent`
- `test_rate_limit_maps_to_429_with_retry_after`
- `test_unconfigured_provider_refuses_honestly`
- `test_check_uses_models_api_and_spends_no_tokens`

## `apps/api/tests/unit/test_docx_text.py` (4)

- `test_paragraphs_tables_tabs_and_tracked_changes`
- `test_not_a_word_file`
- `test_entities_and_doctypes_are_refused`
- `test_zip_bombs_are_refused`

## `apps/api/tests/unit/test_errors_and_middleware.py` (14)

- `test_unknown_route_uses_error_envelope`
- `test_unhandled_exception_returns_generic_500_without_internals`
- `test_safe_request_id_is_propagated`
- `test_unsafe_request_ids_are_replaced[None]`
- `test_unsafe_request_ids_are_replaced[]`
- `test_unsafe_request_ids_are_replaced[short]`
- `test_unsafe_request_ids_are_replaced[has spaces in it]`
- `test_unsafe_request_ids_are_replaced[inject\nnewline-value]`
- `test_unsafe_request_ids_are_replaced[candidate5]`
- `test_cors_allows_configured_origin_only`
- `test_docs_disabled_in_production`
- `test_settings_reject_wrong_url_schemes[database_url-mysql://x@y/z]`
- `test_settings_reject_wrong_url_schemes[redis_url-http://localhost:6379]`
- `test_settings_normalise_plain_postgres_scheme`

## `apps/api/tests/unit/test_executive_rules.py` (3)

- `test_numbers_must_come_from_the_fact_sheet`
- `test_period_defaults_to_month_to_date_and_is_bounded`
- `test_digest_is_stable_and_detects_changes`

## `apps/api/tests/unit/test_finance_calc.py` (12)

- `test_invoice_totals_are_exact`
- `test_tax_rounds_half_up_once_on_the_subtotal`
- `test_invoice_total_limit`
- `test_csv_signs_types_aliases_and_currencies`
- `test_csv_rejects_ambiguous_decimal_commas`
- `test_csv_type_column`
- `test_csv_reports_every_bad_row`
- `test_csv_file_errors[-empty]`
- `test_csv_file_errors[date,amount\n2026-11-01,5\n-Missing: description]`
- `test_csv_file_errors[date,description,amount\n-no transactions]`
- `test_csv_file_errors[date,description,amount\n2026-11-01,caf\xe9,5\n-UTF-8]`
- `test_csv_size_limit`

## `apps/api/tests/unit/test_fx.py` (3)

- `test_converts_between_minor_units_exactly`
- `test_rounds_half_to_even_once`
- `test_invert_and_reject_bad_rates`

## `apps/api/tests/unit/test_gemini_provider.py` (14)

- `test_request_is_translated_for_gemini`
- `test_tool_call_round_trip_keeps_thought_signatures`
- `test_tool_errors_and_missing_ids_are_handled`
- `test_errors_map_to_safe_messages[400-API key not valid. Please pass a valid API key.-provider_auth_failed]`
- `test_errors_map_to_safe_messages[403-Permission denied-provider_auth_failed]`
- `test_errors_map_to_safe_messages[404-models/gemini-4-hydrogen is not found-provider_model_unavailable]`
- `test_errors_map_to_safe_messages[400-secret upstream detail-provider_bad_request]`
- `test_errors_map_to_safe_messages[501-secret upstream detail-provider_error]`
- `test_free_tier_limit_is_a_rate_limit`
- `test_check_lists_models_without_spending_tokens`
- `test_router_sends_each_model_to_its_provider`
- `test_templates_switch_to_a_connected_provider`
- `test_claude_only_tools_are_refused_for_gemini_agents`
- `test_temporary_overload_is_retried`

## `apps/api/tests/unit/test_google_text.py` (3)

- `test_prefers_plain_text_parts`
- `test_strips_html_scripts_and_tags`
- `test_pkce_challenge_is_s256`

## `apps/api/tests/unit/test_governance.py` (17)

- `test_payload_hash_is_canonical_and_tool_bound`
- `test_signature_roundtrip_and_tamper_detection`
- `test_url_syntax_rules[https://hooks.example.com/x-production-True]`
- `test_url_syntax_rules[http://hooks.example.com/x-production-False]`
- `test_url_syntax_rules[http://hooks.example.com/x-development-True]`
- `test_url_syntax_rules[https://user:pass@hooks.example.com/x-development-False]`
- `test_url_syntax_rules[ftp://hooks.example.com/x-development-False]`
- `test_ssrf_targets_are_blocked[http://127.0.0.1:8080/hook]`
- `test_ssrf_targets_are_blocked[http://10.0.0.5/hook]`
- `test_ssrf_targets_are_blocked[http://192.168.1.10/hook]`
- `test_ssrf_targets_are_blocked[http://169.254.169.254/latest/meta-data]`
- `test_ssrf_targets_are_blocked[http://[::1]/hook]`
- `test_ssrf_targets_are_blocked[http://localhost/hook]`
- `test_private_targets_allowed_only_when_enabled`
- `test_credentials_encrypt_decrypt_and_rotate`
- `test_missing_key_is_reported`
- `test_production_rejects_dev_key_and_private_targets`

## `apps/api/tests/unit/test_health.py` (4)

- `test_liveness_reports_service_metadata`
- `test_readiness_is_200_when_all_components_ok`
- `test_readiness_is_503_when_any_component_fails`
- `test_readiness_with_unreachable_dependencies_fails_without_leaking_secrets`

## `apps/api/tests/unit/test_industry_packs.py` (2)

- `test_packs_only_reference_their_own_built_in_agents`
- `test_unknown_pack`

## `apps/api/tests/unit/test_knowledge_text.py` (5)

- `test_detect_type`
- `test_decode_text`
- `test_to_plain_text_strips_html_and_normalizes`
- `test_chunk_text_keeps_paragraphs_and_limits_size`
- `test_format_minor_uses_currency_exponent`

## `apps/api/tests/unit/test_marketing_calc.py` (3)

- `test_content_hash_changes_with_any_field`
- `test_totals_keep_unrecorded_measures_empty`
- `test_click_through_uses_entries_with_both_measures`

## `apps/api/tests/unit/test_operations_rules.py` (4)

- `test_nothing_to_report_when_everything_is_quiet`
- `test_failure_rate_needs_enough_runs_and_a_high_rate`
- `test_bottleneck_needs_a_dominant_step_with_enough_samples`
- `test_critical_findings_come_first`

## `apps/api/tests/unit/test_pdf_text.py` (4)

- `test_text_from_every_page`
- `test_scans_without_text_are_refused_honestly`
- `test_not_a_pdf_and_damaged_pdfs`
- `test_password_protected_pdfs`

## `apps/api/tests/unit/test_security.py` (34)

- `test_password_hash_roundtrip_uses_argon2id`
- `test_verify_password_tolerates_garbage_hash`
- `test_password_policy_rejects[short]`
- `test_password_policy_rejects[xxxxxxxxxxx]`
- `test_password_policy_rejects[            ]`
- `test_password_policy_rejects[password3]`
- `test_password_policy_accepts_twelve_characters`
- `test_access_token_roundtrip`
- `test_expired_token_rejected`
- `test_token_signed_with_other_secret_rejected`
- `test_wrong_issuer_rejected`
- `test_unsigned_alg_none_token_rejected`
- `test_wrong_token_type_rejected`
- `test_tampered_token_rejected`
- `test_refresh_tokens_are_random_and_stored_hashed`
- `test_placeholder_jwt_secret_rejected_in_production`
- `test_short_jwt_secret_rejected`
- `test_secure_cookie_default_by_environment[development-False]`
- `test_secure_cookie_default_by_environment[test-False]`
- `test_secure_cookie_default_by_environment[staging-True]`
- `test_secure_cookie_default_by_environment[production-True]`
- `test_role_ranking`
- `test_slugify[Acme Corp-acme-corp]`
- `test_slugify[  Caf\xe9 D\xe9j\xe0 Vu!! -cafe-deja-vu]`
- `test_slugify[A-org-a]`
- `test_slugify[!!!-org]`
- `test_slugify[xxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxx-xxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxx]`
- `test_unsafe_request_from_foreign_origin_rejected`
- `test_cookie_authenticated_unsafe_request_without_origin_rejected`
- `test_allowed_origin_passes_origin_check`
- `test_protected_endpoint_requires_authentication`
- `test_malformed_authorization_header_rejected`
- `test_invalid_bearer_token_rejected_before_database`
- `test_env_file_lookup_works_outside_the_repo_layout`

## `apps/api/tests/unit/test_totp.py` (3)

- `test_rfc_6238_reference_values`
- `test_verify_allows_one_step_of_drift_and_no_replays`
- `test_secrets_uris_and_recovery_codes`

## Web test files

### `apps/web/src/components/agents/agents.test.tsx`

- explains how to connect a provider and offers templates to admins
- adds a template and opens the new agent
- applies an industry pack and says what it added
- hides configuration actions from members
- refuses to fake a run when no provider is connected
- renders model output as plain text, with usage
- states that temperature is unsupported and saves a new version
- is read-only for members

### `apps/web/src/components/approvals/approval-card.test.tsx`

- shows the exact payload and its fingerprint
- approves by sending the hash of the reviewed payload
- does not offer decisions to members

### `apps/web/src/components/auth/account.test.tsx`

- answers forgot-password the same way and says where dev emails go
- sets a new password with the link token after checking it twice
- asks unverified users to verify and is honest when no email was sent
- reports how many other devices a password change signed out

### `apps/web/src/components/auth/sign-in-form.test.tsx`

- validates input before calling the API
- shows the API
- redirects to a safe
- ignores an off-site
- asks for a two-factor code before finishing sign-in

### `apps/web/src/components/auth/signed-in-devices.test.tsx`

- lists devices and signs out another one

### `apps/web/src/components/auth/two-factor-required.test.tsx`

- tells members without two-factor where to turn it on
- stays hidden when it isn
- sends the change and shows the API

### `apps/web/src/components/auth/two-factor.test.tsx`

- sets up an authenticator and shows recovery codes once
- needs the password and a code to turn it off

### `apps/web/src/components/crm/crm.test.tsx`

- shows exact pipeline totals and an honest empty win rate
- shows referral totals per partner
- hides write controls from viewers
- explains an empty pipeline instead of showing zeros
- labels agent-written history in the contact detail
- lists overdue follow-ups and customers

### `apps/web/src/components/dashboard/platform-status.test.tsx`

- shows Operational with versions when every component is healthy
- treats a 503 readiness payload as Degraded and shows the failing detail
- shows Unreachable when the proxy cannot reach the API
- rejects malformed payloads instead of rendering them

### `apps/web/src/components/executive/executive.test.tsx`

- keeps exact figures and rule-based risks apart from the AI briefing
- explains why a briefing can
- is read-only for viewers and asks for the chosen period

### `apps/web/src/components/finance/finance.test.tsx`

- computes calendar ranges locally
- shows exact totals per currency, including a negative net
- explains an empty period instead of showing zeros
- lists voided transactions with who voided them and why
- only lets admins void, and hides writes from viewers
- validates a new transaction before sending it, in exact minor units
- previews a CSV import and shows every bad row when it is refused
- shows budgets against actual spending, including unbudgeted categories
- shows invoice totals from the server and the payment action
- shows totals in one currency with the recorded rates used
- refuses to show a partial total when a rate is missing
- lets admins record a rate
- hides the form from members

### `apps/web/src/components/integrations/import-schedule.test.tsx`

- schedules a daily import that runs as the admin
- shows why a schedule stopped, without controls for members

### `apps/web/src/components/integrations/oauth-connections.test.tsx`

- shows the connected account with its permissions in plain words
- sends the admin to the provider, but only to a known https host
- is honest about setup and leaves controls to admins
- explains the callback
- lets an admin import a QuickBooks period and shows what the run did
- shows members the import history but not the import controls
- connects Microsoft 365 through Microsoft

### `apps/web/src/components/knowledge/knowledge.test.tsx`

- says it is keyword search and shows cited, highlighted results as text
- points to Documents when the knowledge base is empty
- lists documents and refuses unsupported files before uploading
- hides adding and deleting from viewers

### `apps/web/src/components/marketing/marketing.test.tsx`

- builds Monday-first weeks covering the month
- places content by publication, else by schedule
- round-trips datetime-local values through the browser
- shows recorded results with unrecorded measures blank, not zero
- explains an empty workspace instead of showing zeros
- labels AI drafts and approves the exact text the admin saw
- does not offer review to members
- warns that editing approved content needs a new approval
- checks recorded results before sending them
- puts scheduled content on its day in the calendar

### `apps/web/src/components/modules/module-page.test.tsx`

- states the module is planned and lists its capabilities without sample data
- throws for unknown module ids

### `apps/web/src/components/modules/org-views.test.tsx`

- lets owners invite and manage roles
- shows members read-only and never requests invitations
- mirrors the API
- does not request the log for non-admins
- shows entries newest first, scoped by the organization header
- downloads the CSV for the active organization
- describes known actions and falls back to the raw action

### `apps/web/src/components/modules/plan-usage-card.test.tsx`

- shows counted usage against the plan

### `apps/web/src/components/modules/theme-selector.test.tsx`

- defaults to dark
- switches to light, applies the class and persists the choice

### `apps/web/src/components/operations/operations.test.tsx`

- shows dashes, not zeros, when there is nothing to measure
- lists findings with their evidence, critical first, and exact rates
- asks for the chosen period

### `apps/web/src/components/tasks/tasks.test.tsx`

- explains that Claude must be connected and does not submit
- tells viewers they can read but not start tasks
- submits to the Supervisor by default with Ctrl+Enter
- lets the creator stop a running task
- renders results as plain text and lists delegated agents
- shows events with relative timing

### `apps/web/src/components/workflows/workflows.test.tsx`

- shows workflows, their schedule and recent runs to admins
- lets members run but not define workflows
- says honestly when no AI provider is configured and hides Run
- validates a new workflow before saving
- shows what an inbound trigger watches and why it can
- creates a Slack-triggered workflow with its channel

### `apps/web/src/config/navigation.test.ts`

- contains the six required sidebar groups in order
- has unique ids and hrefs
- documents capabilities and requirements for every planned module
- matches the root only exactly
- prefers the longest matching prefix
- does not match partial segment names
- returns group and page
- omits the group for pages outside the sidebar

### `apps/web/src/lib/api/client.test.ts`

- refreshes once on 401 and retries the original request
- shares one refresh between concurrent 401s
- signals session expiry when refresh fails
- does not refresh for auth endpoints that opt out
- sends JSON bodies with a content type
- maps 422 details to field names
- ignores non-validation errors

### `apps/web/src/lib/safe-redirect.test.ts`

- keeps same-site path %s
