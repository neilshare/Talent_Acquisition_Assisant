import { useState, useRef, useCallback } from "react";
import { Modal, NumberInput, TextInput, Textarea, Stack, SegmentedControl, Text } from "@mantine/core";
import { useTranslation } from "react-i18next";
import { GradientButton } from "../../components/shared/GradientButton";
import { useMutation } from "../../hooks/useApi";
import { createJD, parseJDFile } from "../../api/jds";

interface JDCreateModalProps {
  opened: boolean;
  onClose: () => void;
  onSuccess: () => void;
}

export function JDCreateModal({ opened, onClose, onSuccess }: JDCreateModalProps) {
  const { t } = useTranslation();
  const [mode, setMode] = useState<"manual" | "import">("manual");
  const [title, setTitle] = useState("");
  const [department, setDepartment] = useState("");
  const [location, setLocation] = useState("");
  const [vacancyCount, setVacancyCount] = useState<number | "">("");
  const [rawText, setRawText] = useState("");
  const { execute, loading } = useMutation(createJD);

  const fileInputRef = useRef<HTMLInputElement>(null);
  const [selectedFile, setSelectedFile] = useState<string>("");
  const [parsing, setParsing] = useState(false);

  const handleFileChange = useCallback(
    async (e: React.ChangeEvent<HTMLInputElement>) => {
      const file = e.target.files?.[0];
      if (!file) return;

      setSelectedFile(file.name);
      setParsing(true);
      try {
        const result = await parseJDFile(file);
        setRawText(result.text);
        const nameWithoutExt = result.filename.replace(/\.(txt|docx)$/i, "");
        if (!title) {
          setTitle(nameWithoutExt);
        }
      } catch {
        // error handled by hook
      }
      setParsing(false);
      if (fileInputRef.current) fileInputRef.current.value = "";
    },
    [title]
  );

  const normalizedVacancyCount = vacancyCount === "" ? null : vacancyCount;

  const handleSubmit = async () => {
    try {
      await execute({
        title,
        department,
        location,
        raw_text: rawText,
        vacancy_count: normalizedVacancyCount,
      });
      setTitle("");
      setDepartment("");
      setLocation("");
      setVacancyCount("");
      setRawText("");
      setSelectedFile("");
      setMode("manual");
      onSuccess();
    } catch {
      // error handled by hook
    }
  };

  const handleClose = () => {
    setTitle("");
    setDepartment("");
    setLocation("");
    setVacancyCount("");
    setRawText("");
    setSelectedFile("");
    setMode("manual");
    onClose();
  };

  return (
    <Modal opened={opened} onClose={handleClose} title={t("jd.create")} size="lg">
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
        <NumberInput
          label={t("jd.vacancy_count")}
          placeholder={t("jd.vacancy_count_placeholder")}
          value={vacancyCount}
          onChange={(value) => setVacancyCount(typeof value === "number" ? value : "")}
          min={0}
          allowDecimal={false}
        />

        <SegmentedControl
          data={[
            { value: "manual", label: t("jd.manual_input") },
            { value: "import", label: t("jd.file_import") },
          ]}
          value={mode}
          onChange={(v) => setMode(v as "manual" | "import")}
        />

        {mode === "manual" ? (
          <Textarea
            label={t("jd.raw_text")}
            value={rawText}
            onChange={(e) => setRawText(e.target.value)}
            minRows={8}
            required
          />
        ) : (
          <>
            <input
              type="file"
              ref={fileInputRef}
              style={{ display: "none" }}
              accept=".txt,.docx"
              onChange={handleFileChange}
            />

            <GradientButton
              onClick={() => fileInputRef.current?.click()}
              loading={parsing}
              variant="outline"
            >
              {selectedFile || t("jd.select_file")}
            </GradientButton>
            <Text size="xs" c="dimmed">
              {t("jd.supported_formats")}
            </Text>

            {rawText && (
              <Textarea
                label={t("jd.raw_text")}
                value={rawText}
                onChange={(e) => setRawText(e.target.value)}
                minRows={8}
                autosize
              />
            )}
          </>
        )}

        <GradientButton onClick={handleSubmit} loading={loading} disabled={!title || !rawText}>
          {t("common.save")}
        </GradientButton>
      </Stack>
    </Modal>
  );
}
