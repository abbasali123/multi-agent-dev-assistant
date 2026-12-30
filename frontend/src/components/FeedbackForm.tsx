import { useState } from "react";

interface Props {
  label: string;
  placeholder: string;
  submitLabel: string;
  busy: boolean;
  onSubmit: (text: string) => void;
  onCancel: () => void;
}

export function FeedbackForm({ label, placeholder, submitLabel, busy, onSubmit, onCancel }: Props) {
  const [text, setText] = useState("");
  const valid = text.trim().length >= 3;
  return (
    <form
      className="feedback"
      onSubmit={(e) => {
        e.preventDefault();
        if (valid) onSubmit(text.trim());
      }}
    >
      <label htmlFor="feedback">{label}</label>
      <textarea
        id="feedback"
        value={text}
        placeholder={placeholder}
        onChange={(e) => setText(e.target.value)}
        rows={3}
        autoFocus
      />
      <div className="row">
        <button type="submit" className="btn primary" disabled={!valid || busy}>
          {submitLabel}
        </button>
        <button type="button" className="btn" onClick={onCancel}>
          Cancel
        </button>
      </div>
    </form>
  );
}
