import { useTranslation } from "react-i18next";

export interface FRIAStepData {
  categoryId: string;
  score: number;
  notes: string;
}

interface Question {
  id: string;
  text: string;
}

interface FRIAWizardStepProps {
  categoryId: string;
  categoryName: string;
  categoryDescription: string;
  questions: Question[];
  score: number;
  notes: string;
  onScoreChange: (score: number) => void;
  onNotesChange: (notes: string) => void;
}

const SCORE_DESCRIPTIONS = [
  { value: 1, label: "fria.wizard.score1", color: "border-green-400 bg-green-50 text-green-800" },
  { value: 2, label: "fria.wizard.score2", color: "border-green-300 bg-green-50 text-green-700" },
  { value: 3, label: "fria.wizard.score3", color: "border-amber-400 bg-amber-50 text-amber-800" },
  { value: 4, label: "fria.wizard.score4", color: "border-orange-400 bg-orange-50 text-orange-800" },
  { value: 5, label: "fria.wizard.score5", color: "border-red-500 bg-red-50 text-red-800" },
];

export default function FRIAWizardStep({
  categoryName,
  categoryDescription,
  questions,
  score,
  notes,
  onScoreChange,
  onNotesChange,
}: FRIAWizardStepProps) {
  const { t } = useTranslation();

  return (
    <div className="space-y-6">
      {/* Category info */}
      <div className="bg-blue-50 border border-blue-200 rounded-lg p-4">
        <h3 className="font-semibold text-blue-800 mb-1">{categoryName}</h3>
        <p className="text-sm text-blue-700">{categoryDescription}</p>
      </div>

      {/* Guiding questions */}
      <div>
        <h4 className="font-semibold text-gray-700 mb-3 text-sm uppercase tracking-wide">
          {t("fria.wizard.guidingQuestions")}
        </h4>
        <ul className="space-y-2">
          {questions.map((q) => (
            <li key={q.id} className="flex items-start gap-2 text-sm text-gray-700">
              <span className="mt-1.5 w-1.5 h-1.5 rounded-full bg-primary flex-shrink-0" aria-hidden />
              {q.text}
            </li>
          ))}
        </ul>
      </div>

      {/* Score selector */}
      <fieldset>
        <legend className="font-semibold text-gray-700 mb-3 text-sm uppercase tracking-wide">
          {t("fria.wizard.scoreLabel")}
        </legend>
        <div className="grid grid-cols-1 sm:grid-cols-5 gap-2">
          {SCORE_DESCRIPTIONS.map((s) => (
            <label
              key={s.value}
              className={[
                "flex flex-col items-center p-3 rounded-lg border-2 cursor-pointer transition-all text-center",
                score === s.value
                  ? s.color + " ring-2 ring-offset-1 ring-current"
                  : "border-gray-200 hover:border-gray-300",
              ].join(" ")}
            >
              <input
                type="radio"
                name="fria-score"
                value={s.value}
                checked={score === s.value}
                onChange={() => onScoreChange(s.value)}
                className="sr-only"
              />
              <span className="text-xl font-bold mb-1">{s.value}</span>
              <span className="text-xs font-medium">{t(s.label)}</span>
            </label>
          ))}
        </div>
      </fieldset>

      {/* Notes */}
      <div>
        <label
          htmlFor="step-notes"
          className="block text-sm font-medium text-gray-700 mb-1"
        >
          {t("fria.wizard.notes")}
        </label>
        <textarea
          id="step-notes"
          value={notes}
          onChange={(e) => onNotesChange(e.target.value)}
          rows={4}
          placeholder={t("fria.wizard.notesPlaceholder")}
          className="w-full px-4 py-3 border border-gray-300 rounded-lg text-sm
                     focus:outline-none focus:ring-2 focus:ring-accent resize-vertical
                     placeholder-gray-400"
        />
      </div>
    </div>
  );
}
