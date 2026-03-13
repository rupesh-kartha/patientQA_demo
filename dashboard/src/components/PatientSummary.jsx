import { useEffect, useState } from "react";
import { fetchPatientSummary } from "../api";

function Section({ title, content, icon }) {
  if (!content) return null;
  return (
    <div className="mb-4">
      <h3 className="text-sm font-semibold text-gray-500 uppercase tracking-wide mb-1">
        {icon} {title}
      </h3>
      <pre className="whitespace-pre-wrap text-sm bg-gray-50 rounded p-3 border leading-relaxed">
        {content}
      </pre>
    </div>
  );
}

export default function PatientSummary({ patientId }) {
  const [summary, setSummary] = useState(null);
  const [loading, setLoading] = useState(false);

  useEffect(() => {
    if (!patientId) {
      setSummary(null);
      return;
    }
    setLoading(true);
    fetchPatientSummary(patientId)
      .then(setSummary)
      .catch(() => setSummary(null))
      .finally(() => setLoading(false));
  }, [patientId]);

  if (!patientId) {
    return (
      <div className="flex items-center justify-center h-full text-gray-400">
        Select a patient to view their summary
      </div>
    );
  }

  if (loading) {
    return (
      <div className="flex items-center justify-center h-full text-gray-400">
        Loading summary...
      </div>
    );
  }

  if (!summary) {
    return (
      <div className="flex items-center justify-center h-full text-red-400">
        Failed to load summary
      </div>
    );
  }

  return (
    <div className="bg-white rounded-lg shadow p-5 h-full overflow-y-auto">
      <h2 className="text-xl font-bold mb-4">Patient Summary</h2>
      <Section title="Demographics" content={summary.patient} icon="&#128100;" />
      <Section title="Active Conditions" content={summary.conditions} icon="&#129657;" />
      <Section title="Medications" content={summary.medications} icon="&#128138;" />
      <Section title="Key Observations" content={summary.observations} icon="&#128200;" />
      <Section title="Procedures" content={summary.procedures} icon="&#129658;" />
    </div>
  );
}
