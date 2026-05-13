import { useState } from "react";
import { Modal, TextInput, Textarea, Stack } from "@mantine/core";
import { useTranslation } from "react-i18next";
import { GradientButton } from "../../components/shared/GradientButton";
import { useMutation } from "../../hooks/useApi";
import { createJD } from "../../api/jds";

interface JDCreateModalProps {
  opened: boolean;
  onClose: () => void;
  onSuccess: () => void;
}

export function JDCreateModal({ opened, onClose, onSuccess }: JDCreateModalProps) {
  const { t } = useTranslation();
  const [title, setTitle] = useState("");
  const [department, setDepartment] = useState("");
  const [location, setLocation] = useState("");
  const [rawText, setRawText] = useState("");
  const { execute, loading } = useMutation(createJD);

  const handleSubmit = async () => {
    try {
      await execute({ title, department, location, raw_text: rawText });
      setTitle("");
      setDepartment("");
      setLocation("");
      setRawText("");
      onSuccess();
    } catch {
      // error handled by hook
    }
  };

  return (
    <Modal opened={opened} onClose={onClose} title={t("jd.create")} size="lg">
      <Stack gap="md">
        <TextInput
          label={t("jd.title")}
          value={title}
          onChange={(e) => setTitle(e.target.value)}
          required
        />
        <TextInput
          label={t("jd.department")}
          value={department}
          onChange={(e) => setDepartment(e.target.value)}
          required
        />
        <TextInput
          label={t("jd.location")}
          value={location}
          onChange={(e) => setLocation(e.target.value)}
          required
        />
        <Textarea
          label={t("jd.raw_text")}
          value={rawText}
          onChange={(e) => setRawText(e.target.value)}
          minRows={8}
          required
        />
        <GradientButton onClick={handleSubmit} loading={loading} disabled={!title || !rawText}>
          {t("common.save")}
        </GradientButton>
      </Stack>
    </Modal>
  );
}
