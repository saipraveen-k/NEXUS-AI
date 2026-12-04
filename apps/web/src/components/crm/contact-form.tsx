"use client";

import { zodResolver } from "@hookform/resolvers/zod";
import {
  CONTACT_STAGE_LABEL,
  type Contact,
  type ContactFormValues,
  contactFormSchema,
  contactStageSchema,
} from "@nexus/shared-types";
import { Loader2 } from "lucide-react";
import { useForm } from "react-hook-form";

import { Button } from "@/components/ui/button";
import { DialogDescription, DialogTitle } from "@/components/ui/dialog";
import { Field, fieldControlProps, FormAlert } from "@/components/ui/field";
import { Input } from "@/components/ui/input";
import { Select } from "@/components/ui/select";
import { Textarea } from "@/components/ui/textarea";
import { useSaveContact } from "@/hooks/use-crm";
import { fieldErrors } from "@/lib/api/client";

import { toNull } from "./shared";

function defaults(contact: Contact | null): ContactFormValues {
  return {
    full_name: contact?.full_name ?? "",
    email: contact?.email ?? "",
    phone: contact?.phone ?? "",
    company: contact?.company ?? "",
    job_title: contact?.job_title ?? "",
    stage: contact?.stage ?? "lead",
    source: contact?.source ?? "manual",
    notes: contact?.notes ?? "",
    next_follow_up_on: contact?.next_follow_up_on ?? "",
  };
}

/** Create or edit a contact. Contacts are entered by people; agents cannot create them. */
export function ContactForm({
  contact,
  defaultStage,
  onSaved,
}: {
  contact: Contact | null;
  defaultStage?: Contact["stage"];
  onSaved: (saved: Contact) => void;
}) {
  const save = useSaveContact(contact?.id ?? null);
  const form = useForm<ContactFormValues>({
    resolver: zodResolver(contactFormSchema),
    defaultValues: { ...defaults(contact), ...(contact ? {} : { stage: defaultStage ?? "lead" }) },
  });
  const { errors } = form.formState;
  const serverErrors = fieldErrors(save.error);
  const error = (name: keyof ContactFormValues) => errors[name]?.message ?? serverErrors[name];

  const onSubmit = form.handleSubmit((values) =>
    save.mutate(
      {
        full_name: values.full_name,
        email: toNull(values.email),
        phone: toNull(values.phone),
        company: toNull(values.company),
        job_title: toNull(values.job_title),
        stage: values.stage,
        source: values.source,
        notes: values.notes,
        next_follow_up_on: toNull(values.next_follow_up_on),
      },
      { onSuccess: onSaved },
    ),
  );

  return (
    <form onSubmit={(event) => void onSubmit(event)} className="flex max-h-[80vh] flex-col">
      <div className="space-y-1 border-b border-border px-5 py-4">
        <DialogTitle className="text-[15px] font-semibold text-fg">
          {contact ? `Edit ${contact.full_name}` : "New contact"}
        </DialogTitle>
        <DialogDescription className="text-[13px] text-fg-secondary">
          Contacts are your own records. Agents can read them but never create them.
        </DialogDescription>
      </div>
      <div className="flex-1 space-y-4 overflow-y-auto px-5 py-4">
        <div className="grid gap-3 sm:grid-cols-2">
          <Field id="c-name" label="Full name" error={error("full_name")}>
            <Input
              {...form.register("full_name")}
              {...fieldControlProps("c-name", error("full_name"))}
            />
          </Field>
          <Field id="c-stage" label="Stage">
            <Select id="c-stage" {...form.register("stage")}>
              {contactStageSchema.options.map((stage) => (
                <option key={stage} value={stage}>
                  {CONTACT_STAGE_LABEL[stage]}
                </option>
              ))}
            </Select>
          </Field>
          <Field id="c-email" label="Email (optional)" error={error("email")}>
            <Input
              type="email"
              {...form.register("email")}
              {...fieldControlProps("c-email", error("email"))}
            />
          </Field>
          <Field id="c-phone" label="Phone (optional)" error={error("phone")}>
            <Input {...form.register("phone")} {...fieldControlProps("c-phone", error("phone"))} />
          </Field>
          <Field id="c-company" label="Company (optional)" error={error("company")}>
            <Input
              {...form.register("company")}
              {...fieldControlProps("c-company", error("company"))}
            />
          </Field>
          <Field id="c-title" label="Job title (optional)" error={error("job_title")}>
            <Input
              {...form.register("job_title")}
              {...fieldControlProps("c-title", error("job_title"))}
            />
          </Field>
          <Field
            id="c-source"
            label="Source"
            hint="For example: BNI, website, event"
            error={error("source")}
          >
            <Input
              {...form.register("source")}
              {...fieldControlProps("c-source", error("source"), true)}
            />
          </Field>
          <Field id="c-follow" label="Next follow-up (optional)" error={error("next_follow_up_on")}>
            <Input
              type="date"
              {...form.register("next_follow_up_on")}
              {...fieldControlProps("c-follow", error("next_follow_up_on"))}
            />
          </Field>
        </div>
        <Field id="c-notes" label="Notes (optional)" error={error("notes")}>
          <Textarea
            rows={4}
            {...form.register("notes")}
            {...fieldControlProps("c-notes", error("notes"))}
          />
        </Field>
      </div>
      <div className="space-y-3 border-t border-border px-5 py-4">
        {save.isError && Object.keys(serverErrors).length === 0 ? (
          <FormAlert>{save.error.message}</FormAlert>
        ) : null}
        <div className="flex justify-end">
          <Button type="submit" variant="primary" disabled={save.isPending}>
            {save.isPending ? <Loader2 className="animate-spin" /> : null}
            {contact ? "Save changes" : "Add contact"}
          </Button>
        </div>
      </div>
    </form>
  );
}
