import React from 'react';

export default function DVHChart() {
  return (
    <section className="rounded-xl border border-amber-200 bg-amber-50 p-5" aria-labelledby="dvh-heading">
      <h4 id="dvh-heading" className="text-sm font-bold text-slate-900">
        Dose-volume histogram (DVH)
      </h4>
      <p className="mt-2 text-sm leading-6 text-slate-700">
        No patient-specific DVH is available. This prototype does not import or calculate radiation dose
        from RTDOSE and RTSTRUCT objects, so it will not display sample curves or dose metrics as clinical data.
      </p>
    </section>
  );
}
