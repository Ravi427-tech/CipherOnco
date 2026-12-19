import React, { useState, useEffect, useRef, useCallback } from 'react';
import {
  Users, AlertTriangle, FileText, Calendar, Upload, CheckCircle2, XCircle,
  Edit3, Activity, RefreshCw, Send, ShieldAlert, Sparkles,
  Search, ExternalLink, ClipboardList, HeartPulse
} from 'lucide-react';
import {
  getSystemSummary, getDoctorAlerts, uploadScan,
  confirmFederatedScanLabel,
  getTreatment, getSymptoms, generateTreatment, saveTreatmentDraft, updateTreatmentStatus, sendDoctorChat,
  reviewDoctorAlert, getAppointments, scheduleAppointment, searchClinicalTrials,
  getClinicalTrialTrends,
  getPacsStudies, getPacsSeries, getPacsInstances, getPacsInstance
} from '../services/api';
import DVHChart from './DVHChart';
import CareAIOmniVisionViewer from './CareAIOmniVisionViewer';
import PatientProgressChart from './PatientProgressChart';

const MAX_PACS_SERIES_BYTES = 512 * 1024 * 1024;
const SCAN_CLASS_LABELS = ['No Tumor', 'Glioma', 'Meningioma', 'Pituitary'];

function normalizeClassProbabilities(probabilities) {
  if (!probabilities || SCAN_CLASS_LABELS.some((label) => !Object.hasOwn(probabilities, label))) {
    return [];
  }

  const values = SCAN_CLASS_LABELS.map((label) => Number(probabilities[label]));
  const total = values.reduce((sum, value) => sum + value, 0);
  if (values.some((value) => !Number.isFinite(value) || value < 0) || !Number.isFinite(total) || total <= 0) {
    return [];
  }

  const exactTenths = values.map((value) => (value / total) * 1000);
  const roundedTenths = exactTenths.map(Math.floor);
  const remainingTenths = 1000 - roundedTenths.reduce((sum, value) => sum + value, 0);
  const byLargestRemainder = exactTenths
    .map((value, index) => ({ index, remainder: value - roundedTenths[index] }))
    .sort((left, right) => right.remainder - left.remainder);

  for (let index = 0; index < remainingTenths; index += 1) {
    roundedTenths[byLargestRemainder[index].index] += 1;
  }

  return SCAN_CLASS_LABELS.map((label, index) => ({
    label,
    probability: roundedTenths[index] / 10
  }));
}

function getErrorMessage(error, fallback) {
  const detail = error.response?.data?.detail;
  if (typeof detail === 'string') return detail;
  if (Array.isArray(detail)) {
    return detail.map((item) => `${item.loc?.slice(1).join('.') || 'Request'}: ${item.msg}`).join('; ');
  }
  return error.message || fallback;
}

function appointmentDateHasPassed(appointmentDate) {
  const now = new Date();
  const today = `${now.getFullYear()}-${String(now.getMonth() + 1).padStart(2, '0')}-${String(now.getDate()).padStart(2, '0')}`;
  return appointmentDate < today;
}

export default function DoctorWorkstation({ activePatient, patients, onSelectPatient, initialTab = 'dashboard' }) {
  const [activeTab, setActiveTab] = useState(initialTab);
  const [summary, setSummary] = useState(null);
  const [dashboardError, setDashboardError] = useState('');
  const [registryQuery, setRegistryQuery] = useState('');
  const [alerts, setAlerts] = useState([]);
  const [activeScan, setActiveScan] = useState(null);
  const [symptoms, setSymptoms] = useState([]);
  const [symptomsLoading, setSymptomsLoading] = useState(false);
  const [symptomsError, setSymptomsError] = useState('');
  const [treatment, setTreatment] = useState(null);
  const [appointments, setAppointments] = useState([]);
  const [appointmentDate, setAppointmentDate] = useState('');
  const [appointmentTime, setAppointmentTime] = useState('');
  const [appointmentType, setAppointmentType] = useState('Consultation');
  const [appointmentNotes, setAppointmentNotes] = useState('');
  const [savingAppointment, setSavingAppointment] = useState(false);
  const [appointmentError, setAppointmentError] = useState('');
  const [appointmentLoadError, setAppointmentLoadError] = useState('');
  const [trialCondition, setTrialCondition] = useState('');
  const [trialResults, setTrialResults] = useState(null);
  const [trialSearchError, setTrialSearchError] = useState('');
  const [searchingTrials, setSearchingTrials] = useState(false);
  const [trialTrends, setTrialTrends] = useState(null);
  const [trialTrendsError, setTrialTrendsError] = useState('');
  const [loadingTrialTrends, setLoadingTrialTrends] = useState(false);
  const [trialTrendRefreshKey, setTrialTrendRefreshKey] = useState(0);
  const [uploading, setUploading] = useState(false);
  const [federatedLabelDraft, setFederatedLabelDraft] = useState('');
  const [savingFederatedLabel, setSavingFederatedLabel] = useState(false);
  const [uploadFiles, setUploadFiles] = useState([]);
  const [dicomFiles, setDicomFiles] = useState([]);
  const [selectedDicomFile, setSelectedDicomFile] = useState(null);
  const [pacsStudies, setPacsStudies] = useState([]);
  const [pacsSearchComplete, setPacsSearchComplete] = useState(false);
  const [pacsLoading, setPacsLoading] = useState(false);
  const [pacsError, setPacsError] = useState('');
  const [expandedPacsStudy, setExpandedPacsStudy] = useState(null);
  const [pacsSeries, setPacsSeries] = useState([]);
  const [pacsSeriesLoading, setPacsSeriesLoading] = useState(false);
  const [loadingPacsSeriesUid, setLoadingPacsSeriesUid] = useState('');
  const [pacsTransferProgress, setPacsTransferProgress] = useState({ loaded: 0, total: 0 });
  const [uploadError, setUploadError] = useState('');
  const uploadInputRef = useRef(null);
  const patientDataRequest = useRef(0);
  const pacsRequest = useRef(0);
  const activePatientIdRef = useRef(activePatient?.patient_id);

  const [activePreset, setActivePreset] = useState('standard');
  const displayedClassProbabilities = normalizeClassProbabilities(activeScan?.class_probabilities);
  const activeModelScore = displayedClassProbabilities
    .find(({ label }) => label === activeScan?.diagnosis)?.probability ?? null;
  
  // AI Copilot state
  const [chatMessages, setChatMessages] = useState([
    { role: 'assistant', content: 'Ask a question to search configured, operator-verified reference material. Review all responses before use; this assistant does not provide diagnosis or treatment decisions.' }
  ]);
  const [inputMsg, setInputMsg] = useState('');
  const [chatLoading, setChatLoading] = useState(false);
  const [doctorNote, setDoctorNote] = useState('');
  const [savingTreatment, setSavingTreatment] = useState(false);
  const [treatmentActionError, setTreatmentActionError] = useState('');
  const [reviewingAlertId, setReviewingAlertId] = useState('');
  const [actionSuccessMsg, setActionSuccessMsg] = useState('');

  useEffect(() => {
    setActiveTab(initialTab);
  }, [initialTab]);

  useEffect(() => {
    if (activeTab !== 'trials') return undefined;
    let isCurrent = true;
    getClinicalTrialTrends()
      .then((data) => {
        if (isCurrent) {
          setTrialTrends(data);
          setTrialTrendsError('');
        }
      })
      .catch((error) => {
        if (isCurrent) setTrialTrendsError(getErrorMessage(error, 'Could not load current trial trends.'));
      })
      .finally(() => {
        if (isCurrent) setLoadingTrialTrends(false);
      });
    return () => { isCurrent = false; };
  }, [activeTab, trialTrendRefreshKey]);

  // Fetch Summary & Doctor Alerts on load
  useEffect(() => {
    loadSummaryData();
  }, []);

  // Fetch patient symptom progress and treatment when the active patient changes.
  useEffect(() => {
    activePatientIdRef.current = activePatient?.patient_id;
    if (activePatient?.patient_id) {
      loadPatientData(activePatient.patient_id);
    } else {
      patientDataRequest.current += 1;
      setActiveScan(null);
      setUploadFiles([]);
      setDicomFiles([]);
      setSelectedDicomFile(null);
      setPacsStudies([]);
      setPacsSearchComplete(false);
      pacsRequest.current += 1;
      setExpandedPacsStudy(null);
      setPacsSeries([]);
      setPacsError('');
      if (uploadInputRef.current) uploadInputRef.current.value = '';
      setSymptoms([]);
      setSymptomsError('');
      setTreatment(null);
      setAppointments([]);
    }
  }, [activePatient]);

  const loadSummaryData = async () => {
    setDashboardError('');
    try {
      const sumData = await getSystemSummary();
      setSummary(sumData);
      const alertData = await getDoctorAlerts();
      setAlerts(alertData);
    } catch (err) {
      console.error('Error fetching summary/alerts:', err);
      setDashboardError(getErrorMessage(err, 'Unable to load dashboard data.'));
    }
  };

  const loadPatientData = async (patientId) => {
    const requestId = ++patientDataRequest.current;
    setActiveScan(null);
    setUploadFiles([]);
    setDicomFiles([]);
    setSelectedDicomFile(null);
    setPacsStudies([]);
    setPacsSearchComplete(false);
    setPacsError('');
    setExpandedPacsStudy(null);
    setPacsSeries([]);
    if (uploadInputRef.current) uploadInputRef.current.value = '';
    setSymptoms([]);
    setSymptomsLoading(true);
    setSymptomsError('');
    setTreatment(null);
    setAppointments([]);
    setAppointmentLoadError('');
    setAppointmentError('');
    setAppointmentDate('');
    setAppointmentTime('');
    setAppointmentNotes('');
    const [symptomResult, treatmentResult, appointmentsResult] = await Promise.allSettled([
      getSymptoms(patientId),
      getTreatment(patientId),
      getAppointments(patientId)
    ]);
    if (requestId !== patientDataRequest.current) return;

    if (symptomResult.status === 'fulfilled') {
      setSymptoms(symptomResult.value);
    } else {
      const error = symptomResult.reason;
      setSymptomsError(error?.response?.data?.detail || error?.message || 'Unable to load patient symptom progress.');
    }
    if (treatmentResult.status === 'fulfilled') {
      setTreatment(treatmentResult.value);
      setDoctorNote(treatmentResult.value.doctor_notes || '');
    } else {
      setTreatment(null);
    }
    setAppointments(appointmentsResult.status === 'fulfilled' ? appointmentsResult.value : []);
    setAppointmentLoadError(appointmentsResult.status === 'rejected'
      ? getErrorMessage(appointmentsResult.reason, 'Unable to load appointments.')
      : '');
    setSymptomsLoading(false);
  };

  const handleFileUpload = async (e) => {
    e.preventDefault();
    const fileToAnalyze = dicomFiles.length
      ? selectedDicomFile || dicomFiles[0]
      : uploadFiles[0];
    if (!fileToAnalyze || !activePatient) return;

    setUploading(true);
    setUploadError('');
    const formData = new FormData();
    formData.append('file', fileToAnalyze);
    formData.append('patient_id', activePatient.patient_id);
    formData.append('target_protocol', 'Brain Tumor');

    try {
      const result = await uploadScan(formData);
      const uploadedScan = {
        ...result,
        scan_type: 'Brain MRI research classification',
        file_name: fileToAnalyze.name
      };

      setActiveScan(uploadedScan);
      setFederatedLabelDraft('');
      setUploadError('');
      setUploading(false);
      setActionSuccessMsg(dicomFiles.length
        ? `Selected DICOM slice analyzed. Review the research result for ${fileToAnalyze.name}.`
        : 'Image analyzed by the brain MRI research model. Review the educational result below.');
      setTimeout(() => setActionSuccessMsg(''), 4000);
      setActiveTab('dashboard');
    } catch (err) {
      setUploadError(err.response?.data?.detail || err.message || 'Scan upload failed. Please try again.');
    } finally {
      setUploading(false);
    }
  };

  const handleFindPacsStudies = useCallback(async (patient = activePatient) => {
    if (!patient?.patient_id) return;
    const patientId = patient.patient_id;
    const requestId = ++pacsRequest.current;
    setPacsLoading(true);
    setPacsError('');
    setPacsStudies([]);
    setPacsSearchComplete(false);
    setExpandedPacsStudy(null);
    setPacsSeries([]);
    try {
      const studies = await getPacsStudies(patientId);
      if (pacsRequest.current !== requestId) return;
      setPacsStudies(studies);
      setPacsSearchComplete(true);
    } catch (error) {
      if (pacsRequest.current === requestId) {
        setPacsError(getErrorMessage(error, 'Could not find studies in the configured PACS.'));
      }
    } finally {
      if (pacsRequest.current === requestId) setPacsLoading(false);
    }
  }, [activePatient]);

  useEffect(() => {
    if (activePatient?.patient_id) {
      handleFindPacsStudies(activePatient);
    }
  }, [activePatient, handleFindPacsStudies]);

  const handleShowPacsSeries = async (study) => {
    if (!activePatient?.patient_id) return;
    const patientId = activePatient.patient_id;
    setExpandedPacsStudy(study.study_instance_uid);
    setPacsSeries([]);
    setPacsError('');
    setPacsSeriesLoading(true);
    try {
      const series = await getPacsSeries(patientId, study.study_instance_uid);
      if (activePatientIdRef.current !== patientId) return;
      setPacsSeries(series);
    } catch (error) {
      if (activePatientIdRef.current === patientId) {
        setPacsError(getErrorMessage(error, 'Could not load study series from PACS.'));
      }
    } finally {
      setPacsSeriesLoading(false);
    }
  };

  const handleOpenPacsSeries = async (study, series) => {
    if (!activePatient?.patient_id) return;
    const patientId = activePatient.patient_id;
    setLoadingPacsSeriesUid(series.series_instance_uid);
    setPacsTransferProgress({ loaded: 0, total: 0 });
    setPacsError('');
    try {
      const instances = await getPacsInstances(patientId, study.study_instance_uid, series.series_instance_uid);
      if (activePatientIdRef.current !== patientId) return;
      if (!instances.length) throw new Error('This PACS series has no retrievable DICOM instances.');
      setPacsTransferProgress({ loaded: 0, total: instances.length });

      const loadedFiles = [];
      let totalBytes = 0;
      for (let offset = 0; offset < instances.length; offset += 2) {
        if (activePatientIdRef.current !== patientId) return;
        const batch = instances.slice(offset, offset + 2);
        const downloaded = await Promise.all(batch.map(async (instance, batchIndex) => ({
          instance,
          blob: await getPacsInstance(
            patientId,
            study.study_instance_uid,
            series.series_instance_uid,
            instance.sop_instance_uid
          ),
          index: offset + batchIndex + 1
        })));
        totalBytes += downloaded.reduce((sum, item) => sum + item.blob.size, 0);
        if (totalBytes > MAX_PACS_SERIES_BYTES) {
          throw new Error('This series exceeds the 512 MB browser viewing limit. Choose a smaller series.');
        }
        loadedFiles.push(...downloaded.map(({ instance, blob, index }) => new File(
          [blob],
          `${instance.instance_number || index}.dcm`,
          { type: 'application/dicom' }
        )));
        setPacsTransferProgress({ loaded: loadedFiles.length, total: instances.length });
      }
      if (activePatientIdRef.current !== patientId) return;
      setUploadFiles(loadedFiles);
      setDicomFiles(loadedFiles);
      setSelectedDicomFile(loadedFiles[0]);
      setActiveScan(null);
      if (uploadInputRef.current) uploadInputRef.current.value = '';
      setActionSuccessMsg('PACS study opened in the DICOM viewer. Select a slice to analyze.');
      setTimeout(() => setActionSuccessMsg(''), 4000);
    } catch (error) {
      if (activePatientIdRef.current === patientId) {
        setPacsError(getErrorMessage(error, 'Could not retrieve the DICOM series from PACS.'));
      }
    } finally {
      setLoadingPacsSeriesUid('');
      setPacsTransferProgress({ loaded: 0, total: 0 });
    }
  };

  const handleGenerateTreatment = async () => {
    if (!activePatient) return;
    try {
      const plan = await generateTreatment({
        patient_id: activePatient.patient_id
      });
      setTreatment(plan);
      setDoctorNote(plan.doctor_notes || '');
      setActionSuccessMsg('Blank clinician-authored plan draft created. No treatment was recommended.');
      setTimeout(() => setActionSuccessMsg(''), 4000);
    } catch (error) {
      window.alert('Could not create plan draft: ' + getErrorMessage(error, 'Request failed.'));
    }
  };

  const handleSaveTreatmentDraft = async () => {
    if (!treatment?.treatment_id) return;
    setSavingTreatment(true);
    setTreatmentActionError('');
    try {
      const saved = await saveTreatmentDraft(treatment.treatment_id, {
        plan_type: treatment.plan_type,
        technique: treatment.technique,
        total_dose_gy: treatment.total_dose_gy === '' || treatment.total_dose_gy == null
          ? null
          : Number(treatment.total_dose_gy),
        fractions: treatment.fractions === '' || treatment.fractions == null
          ? null
          : Number(treatment.fractions),
        schedule: treatment.schedule,
        intent: treatment.intent,
        doctor_notes: doctorNote,
        patient_instructions: treatment.patient_instructions || ''
      });
      setTreatment(saved);
      setActionSuccessMsg('Clinician-entered draft saved.');
      setTimeout(() => setActionSuccessMsg(''), 4000);
    } catch (error) {
      setActionSuccessMsg('');
      setTreatmentActionError(`Could not save plan draft: ${getErrorMessage(error, 'Request failed.')}`);
    } finally {
      setSavingTreatment(false);
    }
  };

  const handleTreatmentAction = async (status) => {
    if (!treatment?.treatment_id || savingTreatment) return;
    setTreatmentActionError('');
    if (status === 'Approved') {
      const dose = Number(treatment.total_dose_gy);
      const fractions = Number(treatment.fractions);
      const missingFields = [
        !treatment.technique?.trim() && 'technique',
        !(dose > 0) && 'a dose greater than zero',
        !(Number.isInteger(fractions) && fractions > 0) && 'a positive whole number of fractions',
        !treatment.schedule?.trim() && 'schedule',
        !treatment.intent?.trim() && 'intent'
      ].filter(Boolean);
      if (missingFields.length) {
        setTreatmentActionError(`Complete ${missingFields.join(', ')} before approving this plan.`);
        return;
      }
    }

    setSavingTreatment(true);
    try {
      const saved = await saveTreatmentDraft(treatment.treatment_id, {
        plan_type: treatment.plan_type,
        technique: treatment.technique,
        total_dose_gy: treatment.total_dose_gy === '' || treatment.total_dose_gy == null
          ? null
          : Number(treatment.total_dose_gy),
        fractions: treatment.fractions === '' || treatment.fractions == null
          ? null
          : Number(treatment.fractions),
        schedule: treatment.schedule,
        intent: treatment.intent,
        doctor_notes: doctorNote,
        patient_instructions: treatment.patient_instructions || ''
      });
      const result = await updateTreatmentStatus(treatment.treatment_id, {
        status,
        doctor_notes: doctorNote
      });
      setTreatment({ ...saved, status: result.new_status, doctor_notes: doctorNote });
      setActionSuccessMsg(`Treatment plan successfully marked as ${status}!`);
      setTimeout(() => setActionSuccessMsg(''), 4000);
    } catch (err) {
      setTreatmentActionError(`Could not ${status.toLowerCase()} the plan: ${getErrorMessage(err, 'Request failed.')}`);
    } finally {
      setSavingTreatment(false);
    }
  };

  const handleScheduleAppointment = async (event) => {
    event.preventDefault();
    if (!activePatient) return;
    setSavingAppointment(true);
    setAppointmentError('');
    try {
      const appointment = await scheduleAppointment({
        patient_id: activePatient.patient_id,
        appointment_date: appointmentDate,
        appointment_time: appointmentTime,
        appointment_type: appointmentType,
        notes: appointmentNotes
      });
      setAppointments((current) => [...current, appointment].sort((a, b) =>
        `${a.appointment_date} ${a.appointment_time}`.localeCompare(`${b.appointment_date} ${b.appointment_time}`)
      ));
      setAppointmentDate('');
      setAppointmentTime('');
      setAppointmentNotes('');
      setActionSuccessMsg('Appointment added to this patient’s record.');
      setTimeout(() => setActionSuccessMsg(''), 4000);
    } catch (error) {
      setAppointmentError(getErrorMessage(error, 'Could not schedule the appointment.'));
    } finally {
      setSavingAppointment(false);
    }
  };

  const handleTrialSearch = async (event) => {
    event.preventDefault();
    if (!trialCondition.trim()) return;
    setSearchingTrials(true);
    setTrialSearchError('');
    setTrialResults(null);
    try {
      const results = await searchClinicalTrials(trialCondition.trim());
      setTrialResults(results);
    } catch (error) {
      setTrialSearchError(getErrorMessage(error, 'Could not search ClinicalTrials.gov.'));
    } finally {
      setSearchingTrials(false);
    }
  };

  const handleReviewAlert = async (report) => {
    setReviewingAlertId(report.symptom_id);
    try {
      await reviewDoctorAlert(report.symptom_id);
      setAlerts((current) => current.filter((item) => item.symptom_id !== report.symptom_id));
      setActionSuccessMsg('Symptom report marked reviewed and recorded in the audit log.');
      setTimeout(() => setActionSuccessMsg(''), 4000);
    } catch (error) {
      window.alert('Could not record symptom review: ' + getErrorMessage(error, 'Request failed.'));
    } finally {
      setReviewingAlertId('');
    }
  };

  const handleSendMessage = async (e) => {
    e.preventDefault();
    if (!inputMsg.trim()) return;

    const userText = inputMsg;
    setInputMsg('');
    const newMessages = [...chatMessages, { role: 'user', content: userText }];
    setChatMessages(newMessages);
    setChatLoading(true);

    try {
      const context = {
        patient_name: activePatient?.full_name,
        diagnosis: activePatient?.diagnosis_history,
        scan_diagnosis: activeScan?.diagnosis || 'Not available'
      };
      const res = await sendDoctorChat(newMessages, activePatient?.patient_id, context);
      setChatMessages([...newMessages, { role: 'assistant', content: res.reply }]);
    } catch (err) {
      setChatMessages([...newMessages, { role: 'assistant', content: 'Apologies Doctor, unable to reach Groq copilot server at this moment.' }]);
    } finally {
      setChatLoading(false);
    }
  };

  return (
    <div className="space-y-5">
      {/* Top Active Patient EHR Summary Banner */}
      {activePatient && (
        <div className="bg-white border border-slate-200 border-l-4 border-l-blue-600 rounded-xl p-4 shadow-xs flex flex-col md:flex-row md:items-center justify-between gap-4">
          <div>
            <div className="flex items-center space-x-2">
              <span className="text-xs font-bold uppercase tracking-wider text-blue-600 bg-blue-50 px-2.5 py-0.5 rounded-full border border-blue-200">
                Active EHR Record
              </span>
              <span className="text-xs font-semibold text-slate-500">MRN ID: {activePatient.patient_id}</span>
            </div>
            <h2 className="text-lg font-bold text-slate-900 mt-1 font-heading">
              {activePatient.full_name} ({activePatient.age} {activePatient.gender})
            </h2>
            <p className="text-xs text-slate-600 mt-0.5">
              <span className="font-semibold text-slate-800 font-heading">Condition:</span> {activePatient.diagnosis_history} |{' '}
              <span className="font-semibold text-slate-800 font-heading">Blood Group:</span> {activePatient.blood_group} |{' '}
              <span className="font-semibold text-slate-800 font-heading">Record status:</span> {activePatient.status || 'Not recorded'}
            </p>
            <p className="mt-1 text-xs text-slate-600">
              <span className="font-semibold text-slate-800">Current medications:</span> {activePatient.medications || 'None recorded'}
              {activePatient.emergency_contact && (
                <> <span className="px-1 text-slate-400">|</span> <span className="font-semibold text-slate-800">Emergency contact:</span> {activePatient.emergency_contact}</>
              )}
            </p>
          </div>

          <div className="flex items-center text-xs">
            <div className="bg-red-50 p-2.5 rounded-lg border border-red-200 text-red-700 font-semibold">
              ⚠️ Allergies: {activePatient.allergies || 'None recorded'}
            </div>
          </div>
        </div>
      )}

          {patients.length > 0 && (
            <aside className="rounded-xl border border-slate-200 bg-white p-4 shadow-xs">
              <div className="grid gap-4 lg:grid-cols-[minmax(0,1fr)_minmax(280px,0.8fr)]">
                <div className="min-w-0">
                  <h3 className="text-xs font-bold uppercase tracking-wider text-slate-500">Selected patient</h3>
                  {activePatient ? (
                    <div className="mt-2 flex flex-wrap items-center gap-x-4 gap-y-1">
                      <span className="text-sm font-bold text-slate-900">{activePatient.full_name}</span>
                      <span className="font-mono text-xs text-slate-500">{activePatient.patient_id}</span>
                      <span className="text-xs text-slate-600">{activePatient.age} · {activePatient.gender}</span>
                      <span className="text-xs text-slate-600">{activePatient.status || 'Status not recorded'}</span>
                      {activePatient.diagnosis_history && <span className="truncate text-xs text-blue-800">{activePatient.diagnosis_history}</span>}
                    </div>
                  ) : <p className="mt-2 text-sm text-slate-500">Choose a patient record to continue.</p>}
                </div>
                <label className="block text-xs font-semibold text-slate-600">
                  Find a patient
                  <div className="relative mt-1.5">
                    <Search className="absolute left-3 top-2.5 h-4 w-4 text-slate-400" />
                    <input
                      value={registryQuery}
                      onChange={(event) => setRegistryQuery(event.target.value)}
                      placeholder="Search by name or patient ID"
                      className="w-full rounded-lg border border-slate-300 bg-white py-2 pl-9 pr-3 text-sm font-normal text-slate-900"
                    />
                  </div>
                </label>
              </div>
              {registryQuery.trim() && (
                <div className="mt-3 max-h-48 overflow-y-auto rounded-lg border border-slate-100">
                  {patients
                    .filter((patient) => `${patient.full_name} ${patient.patient_id}`.toLowerCase().includes(registryQuery.trim().toLowerCase()))
                    .slice(0, 8)
                    .map((patient) => (
                      <button
                        key={patient.patient_id}
                        onClick={() => {
                          onSelectPatient?.(patient.patient_id);
                          setRegistryQuery('');
                        }}
                        className="flex w-full items-center justify-between gap-3 border-b border-slate-100 px-3 py-2 text-left last:border-b-0 hover:bg-blue-50"
                      >
                        <span className="truncate text-sm font-semibold text-slate-800">{patient.full_name}</span>
                        <span className="shrink-0 font-mono text-xs text-slate-500">{patient.patient_id}</span>
                      </button>
                    ))}
                  {patients.filter((patient) => `${patient.full_name} ${patient.patient_id}`.toLowerCase().includes(registryQuery.trim().toLowerCase())).length === 0 && (
                    <p className="px-3 py-3 text-sm text-slate-500">No matching patient records.</p>
                  )}
                </div>
              )}
            </aside>
          )}

          {/* Doctor Action Success Toast */}
      {actionSuccessMsg && (
        <div className="bg-emerald-50 border border-emerald-300 text-emerald-800 px-4 py-3 rounded-xl text-xs font-semibold flex items-center gap-2 shadow-xs">
          <CheckCircle2 className="w-4 h-4 text-emerald-600" />
          <span>{actionSuccessMsg}</span>
        </div>
      )}

      <nav aria-label="Doctor workspace sections" className="flex gap-2 overflow-x-auto rounded-xl border border-slate-200 bg-white p-2 shadow-xs">
        {[
          { id: 'dashboard', label: 'Overview & scan review', icon: HeartPulse },
          { id: 'records', label: 'Patient records', icon: ClipboardList },
          { id: 'treatment', label: 'Treatment planning', icon: FileText },
          { id: 'copilot', label: 'Clinical copilot', icon: Sparkles },
          { id: 'appointments', label: 'Appointments', icon: Calendar },
          { id: 'trials', label: 'Trial registry', icon: Search }
        ].map(({ id, label, icon: Icon }) => (
          <button
            key={label}
            onClick={() => setActiveTab(id)}
            aria-current={activeTab === id ? 'page' : undefined}
            className={`inline-flex shrink-0 items-center gap-2 rounded-lg px-3 py-2 text-xs font-semibold transition-colors ${
              activeTab === id
                ? 'bg-blue-700 text-white shadow-sm'
                : 'text-slate-600 hover:bg-slate-100 hover:text-slate-900'
            }`}
          >
            <Icon className="h-4 w-4" />
            {label}
          </button>
        ))}
      </nav>

      {/* MAIN SPLIT-SCREEN WORKSTATION DASHBOARD (Matching Preview Mockup 100%) */}
      {activeTab === 'dashboard' && (
        <div className="space-y-5">
          <section aria-label="Operational overview" className="space-y-3">
            <div className="flex items-center justify-between gap-3">
              <div>
                <h2 className="text-lg font-bold text-slate-900">Clinical overview</h2>
                <p className="text-xs text-slate-500">Counts from records currently saved in this demo workspace.</p>
              </div>
              <button onClick={loadSummaryData} className="inline-flex items-center gap-2 rounded-lg border border-slate-300 bg-white px-3 py-2 text-xs font-semibold text-slate-700 hover:bg-slate-50">
                <RefreshCw className="h-3.5 w-3.5" /> Refresh
              </button>
            </div>
            {dashboardError && <p role="alert" className="rounded-lg border border-red-200 bg-red-50 p-3 text-sm text-red-700">{dashboardError}</p>}
            <div className="grid grid-cols-2 gap-3 sm:grid-cols-3 xl:grid-cols-6">
              {[
                { label: 'Patient records', value: summary?.total_patients, icon: Users, iconClass: 'text-blue-600' },
                { label: 'Active records', value: summary?.active_patients, icon: Activity, iconClass: 'text-emerald-600' },
                { label: 'Open symptom flags', value: summary?.symptom_alerts, icon: AlertTriangle, iconClass: 'text-amber-600' },
                { label: 'High-severity reports', value: summary?.high_risk_alerts, icon: ShieldAlert, iconClass: 'text-rose-600' },
                { label: 'Plans pending review', value: summary?.pending_plans, icon: FileText, iconClass: 'text-violet-600' },
                { label: 'Visits in next 7 days', value: summary?.upcoming_visits, icon: Calendar, iconClass: 'text-cyan-600' }
              ].map(({ label, value, icon: Icon, iconClass }) => (
                <div key={label} className="rounded-xl border border-slate-200 bg-white p-4 shadow-xs">
                  <div className="flex items-center justify-between gap-2">
                    <span className="text-xs font-semibold text-slate-500">{label}</span>
                    <Icon className={`h-4 w-4 ${iconClass}`} />
                  </div>
                  <p className="mt-2 text-2xl font-bold text-slate-900">{Number.isFinite(value) ? value : '—'}</p>
                </div>
              ))}
            </div>
            <p className="text-[11px] leading-4 text-slate-500">
              Symptom flags and severity counts reflect patient-entered reports; they are not diagnoses, risk scores, or clinical triage.
            </p>
          </section>
          <PatientProgressChart symptoms={symptoms} loading={symptomsLoading} error={symptomsError} />
          <div className="grid grid-cols-1 lg:grid-cols-12 gap-5 items-start">
          {/* LEFT COLUMN: 2D scan review and study controls */}
          <div className="lg:col-span-7 space-y-4">
            <CareAIOmniVisionViewer
              activeScan={activeScan}
              activePreset={activePreset}
              setActivePreset={setActivePreset}
              dicomFiles={dicomFiles}
              onSliceChange={setSelectedDicomFile}
            />

            <section className="space-y-3 rounded-xl border border-blue-200 bg-white p-4 shadow-xs">
              <div className="flex flex-wrap items-center justify-between gap-3">
                <div>
                  <h4 className="text-sm font-bold text-slate-900">Scan-center studies</h4>
                  <p className="mt-1 text-xs text-slate-500">
                    Automatically showing files for {activePatient?.full_name || 'the selected patient'} (
                    <span className="font-mono font-semibold">{activePatient?.patient_id || 'ID unavailable'}</span>) from the connected hospital server.
                    Open a series directly in the viewer; no re-upload is needed.
                  </p>
                </div>
                <button
                  type="button"
                  onClick={() => handleFindPacsStudies()}
                  disabled={!activePatient || pacsLoading}
                  className="inline-flex items-center gap-2 rounded-lg bg-blue-700 px-3 py-2 text-xs font-semibold text-white hover:bg-blue-800 disabled:cursor-not-allowed disabled:opacity-50"
                >
                  <Search className="h-3.5 w-3.5" />
                  {pacsLoading ? 'Loading studies…' : 'Refresh studies'}
                </button>
              </div>
              {pacsError && <p role="alert" className="rounded-lg border border-red-200 bg-red-50 p-3 text-xs text-red-700">{pacsError}</p>}
              {pacsStudies.length > 0 && (
                <div className="space-y-2">
                  {pacsStudies.map((study) => (
                    <article key={study.study_instance_uid} className="rounded-lg border border-slate-200">
                      <div className="flex flex-wrap items-center justify-between gap-3 p-3">
                        <div className="min-w-0">
                          <p className="truncate text-sm font-semibold text-slate-800">{study.description || 'Imaging study'}</p>
                          <p className="mt-1 text-xs text-slate-500">
                            {study.study_date || 'Date unavailable'}
                            {study.modalities ? ` · ${study.modalities}` : ''}
                            {study.accession_number ? ` · Accession ${study.accession_number}` : ''}
                            {study.patient_name ? ` · ${study.patient_name}` : ''}
                          </p>
                        </div>
                        <button
                          type="button"
                          onClick={() => handleShowPacsSeries(study)}
                          className="shrink-0 rounded-md border border-blue-200 px-3 py-1.5 text-xs font-semibold text-blue-700 hover:bg-blue-50"
                        >
                          {expandedPacsStudy === study.study_instance_uid ? 'Refresh series' : 'View series'}
                        </button>
                      </div>
                      {expandedPacsStudy === study.study_instance_uid && (
                        <div className="space-y-2 border-t border-slate-100 bg-slate-50 p-3">
                          {pacsSeriesLoading && <p className="text-xs text-slate-500">Loading series…</p>}
                          {!pacsSeriesLoading && pacsSeries.map((series) => {
                            const exceedsViewerLimit = Number(series.instance_count) > 250;
                            return (
                              <div key={series.series_instance_uid} className="flex flex-wrap items-center justify-between gap-3 rounded-md bg-white p-3">
                                <div className="min-w-0">
                                  <p className="truncate text-xs font-semibold text-slate-800">{series.description || 'DICOM series'}</p>
                                  <p className="mt-1 text-[11px] text-slate-500">
                                    {series.modality || 'Modality unavailable'} · {series.instance_count ?? 'Unknown'} instance(s)
                                  </p>
                                  {exceedsViewerLimit && <p className="mt-1 text-[11px] text-amber-700">This series is over the 250-instance viewer limit.</p>}
                                </div>
                                <button
                                  type="button"
                                  onClick={() => handleOpenPacsSeries(study, series)}
                                  disabled={Boolean(loadingPacsSeriesUid) || exceedsViewerLimit}
                                  className="shrink-0 rounded-md bg-emerald-700 px-3 py-1.5 text-xs font-semibold text-white hover:bg-emerald-800 disabled:opacity-50"
                                >
                                  {loadingPacsSeriesUid === series.series_instance_uid
                                    ? `Loading ${pacsTransferProgress.loaded}/${pacsTransferProgress.total}…`
                                    : 'Open in DICOM viewer'}
                                </button>
                              </div>
                            );
                          })}
                          {!pacsSeriesLoading && pacsSeries.length === 0 && !pacsError && (
                            <p className="text-xs text-slate-500">No series are available for this study.</p>
                          )}
                        </div>
                      )}
                    </article>
                  ))}
                </div>
              )}
              {!pacsLoading && !pacsSearchComplete && pacsStudies.length === 0 && !pacsError && (
                <p className="text-xs text-slate-500">Automatically checking the hospital server for this patient’s studies…</p>
              )}
              {pacsSearchComplete && pacsStudies.length === 0 && !pacsError && (
                <p className="text-xs text-slate-500">No scan files are currently stored under this patient’s registered ID or name on the connected server.</p>
              )}
            </section>

            {/* Scan Ingestion Upload Box */}
            <div className="bg-white border border-slate-200 rounded-xl p-4 shadow-xs">
              <div className="mb-3 flex items-center gap-3">
                <span className="flex h-10 w-10 items-center justify-center rounded-xl bg-blue-50 text-blue-600">
                  <Upload className="h-5 w-5" />
                </span>
                <div>
                  <h4 className="text-sm font-bold text-slate-900 font-heading">Open a DICOM study or brain MRI image</h4>
                  <p className="text-xs text-slate-500">Browse a DICOM series, then classify the selected slice for research</p>
                </div>
              </div>
              <form onSubmit={handleFileUpload} className="flex flex-col gap-3">
                <label className="flex cursor-pointer items-center justify-center gap-2 rounded-lg border border-slate-300 bg-slate-50 px-4 py-3 text-xs font-semibold text-slate-700 transition-colors hover:bg-slate-100">
                  <Upload className="h-4 w-4 text-blue-600" />
                  {uploadFiles.length
                    ? `${dicomFiles.length ? `${dicomFiles.length} DICOM files selected` : uploadFiles[0].name}`
                    : 'Choose DICOM files or one image'}
                  <input
                    ref={uploadInputRef}
                    type="file"
                    multiple
                    accept=".dcm,.dicom,.ima,.png,.jpg,.jpeg,.tif,.tiff,.bmp,application/dicom,image/*"
                    onChange={(e) => {
                      const files = Array.from(e.target.files || []);
                      const isDicom = (file) => /\.(dcm|dicom|ima)$/i.test(file.name) || file.type === 'application/dicom';
                      const dicomSelection = files.length > 0 && files.every(isDicom);
                      setUploadFiles(files);
                      setDicomFiles(dicomSelection ? files : []);
                      setSelectedDicomFile(dicomSelection ? files[0] : null);
                      setActiveScan(null);
                      setUploadError(files.length > 1 && !dicomSelection
                        ? 'Choose one raster image, or select only DICOM files for a series.'
                        : '');
                    }}
                    className="sr-only"
                  />
                </label>
                <button
                  type="submit"
                  disabled={uploading || !uploadFiles.length || (uploadFiles.length > 1 && !dicomFiles.length)}
                  className="bg-blue-600 hover:bg-blue-700 text-white font-semibold text-sm py-3 px-4 rounded-lg shadow-xs transition-all flex items-center justify-center gap-1.5 disabled:opacity-50"
                >
                  {uploading ? 'Loading model / analyzing…' : dicomFiles.length ? 'Analyze selected DICOM slice' : 'Analyze image'}
                </button>
              </form>
              {uploadError && <p role="alert" className="mt-2 text-xs font-medium text-red-700">{uploadError}</p>}
              <p className="mt-2 text-[11px] text-slate-500">
                Choose multiple DICOM instances from one study to browse slices, or one PNG/JPG/TIFF/BMP image. AI scores apply to one selected slice only; first analysis downloads the model weights.
                {uploadFiles.length ? ` ${dicomFiles.length ? `${dicomFiles.length} DICOM file(s) selected` : `Selected: ${uploadFiles[0].name} (${(uploadFiles[0].size / (1024 * 1024)).toFixed(1)} MB)`}` : ''}
              </p>
            </div>
          </div>

          {/* RIGHT COLUMN: Patient classification result and triage queue */}
          <div className="lg:col-span-5 space-y-4">
            {/* Current uploaded-image classification */}
            <div className="bg-white border border-slate-200 rounded-xl p-4 shadow-xs">
              <h4 className="text-xs font-bold text-slate-500 uppercase tracking-wider mb-3 font-heading">
                Selected slice analysis
              </h4>
              {activeScan?.file_name && (
                <p className="mb-3 truncate text-[11px] text-slate-500">Analyzed file: {activeScan.file_name}</p>
              )}
              <div className="grid grid-cols-3 gap-3 text-center">
                <div className="bg-slate-50 p-3 rounded-lg border border-slate-200">
                  <span className="text-[10px] font-bold text-slate-500 uppercase tracking-wider block">Model</span>
                  <div className="text-sm font-black text-slate-900 mt-1 font-heading">{activeScan?.model_name ? 'SigLIP 2' : 'Ready'}</div>
                </div>
                <div className="bg-emerald-50 p-3 rounded-lg border border-emerald-200">
                  <span className="text-[10px] font-bold text-emerald-800 uppercase tracking-wider block">Top class</span>
                  <div className="text-sm font-black text-emerald-700 mt-1 font-heading">
                    {activeScan?.diagnosis || '—'}
                  </div>
                </div>
                <div className="bg-slate-50 p-3 rounded-lg border border-slate-200">
                  <span className="text-[10px] font-bold text-slate-500 uppercase tracking-wider block">Model score</span>
                  <div className="text-xl font-black text-slate-900 mt-1 font-heading">
                    {Number.isFinite(activeModelScore) ? `${activeModelScore.toFixed(1)}%` : '—'}
                  </div>
                </div>
              </div>
              {activeScan?.class_probabilities && displayedClassProbabilities.length > 0 && (
                <div className="mt-4 space-y-3">
                  {displayedClassProbabilities.map(({ label, probability }) => (
                    <div key={label}>
                      <div className="mb-1 flex items-center justify-between text-xs">
                        <span className="font-medium text-slate-700">{label}</span>
                        <span className="font-mono font-semibold text-slate-600">{Number(probability).toFixed(1)}%</span>
                      </div>
                      <div className="h-2 overflow-hidden rounded-full bg-slate-100">
                        <div
                          className="h-full rounded-full bg-gradient-to-r from-blue-500 to-indigo-500 transition-[width] duration-500"
                          style={{ width: `${Math.min(100, Math.max(0, Number(probability) || 0))}%` }}
                        />
                      </div>
                    </div>
                  ))}
                  <p className="text-[10px] text-slate-500">
                    Scores are normalized to total 100% for display and are not clinically calibrated.
                  </p>
                </div>
              )}
              {activeScan?.class_probabilities && displayedClassProbabilities.length === 0 && (
                <p role="alert" className="mt-4 text-xs text-red-700">
                  Class scores are unavailable because the prediction did not contain valid scores for all four classes.
                </p>
              )}
              {activeScan?.scan_id && (
                <div className="mt-4 rounded-lg border border-indigo-200 bg-indigo-50 p-3">
                  <div className="flex flex-wrap items-start justify-between gap-3">
                    <div>
                      <h5 className="text-xs font-bold text-indigo-950">Federated training · this site only</h5>
                      <p className="mt-1 text-[11px] leading-5 text-indigo-900">
                        This image is not included automatically. Confirm the ground-truth class only after clinical review.
                        The image and label stay in this site’s local scan store; the federation receives encrypted model updates only.
                      </p>
                    </div>
                    {activeScan.federated_label ? (
                      <span className="rounded-full bg-emerald-100 px-2.5 py-1 text-[10px] font-bold text-emerald-900">
                        Confirmed: {activeScan.federated_label}
                      </span>
                    ) : null}
                  </div>
                  <form
                    className="mt-3 flex flex-col gap-2 sm:flex-row"
                    onSubmit={async (event) => {
                      event.preventDefault();
                      if (!federatedLabelDraft || !activeScan.scan_id) return;
                      setSavingFederatedLabel(true);
                      setUploadError('');
                      try {
                        const response = await confirmFederatedScanLabel(activeScan.scan_id, federatedLabelDraft);
                        setActiveScan((current) => current?.scan_id === response.scan_id
                          ? {
                            ...current,
                            federated_label: response.federated_label,
                            federated_label_confirmed_at: response.federated_label_confirmed_at,
                            eligible_for_federated_training: response.eligible_for_site_local_training
                          }
                          : current);
                        setActionSuccessMsg('Doctor-confirmed label saved for site-local federated training.');
                        setTimeout(() => setActionSuccessMsg(''), 4000);
                      } catch (error) {
                        setUploadError(getErrorMessage(error, 'Could not confirm the federated training label.'));
                      } finally {
                        setSavingFederatedLabel(false);
                      }
                    }}
                  >
                    <label className="sr-only" htmlFor="federated-scan-label">Doctor-confirmed MRI class</label>
                    <select
                      id="federated-scan-label"
                      value={federatedLabelDraft}
                      onChange={(event) => setFederatedLabelDraft(event.target.value)}
                      required
                      className="min-w-0 flex-1 rounded-lg border border-indigo-200 bg-white px-3 py-2 text-xs text-slate-900"
                    >
                      <option value="">Select doctor-confirmed class</option>
                      {['No Tumor', 'Glioma', 'Meningioma', 'Pituitary'].map((label) => (
                        <option key={label} value={label}>{label}</option>
                      ))}
                    </select>
                    <button
                      type="submit"
                      disabled={savingFederatedLabel || !federatedLabelDraft}
                      className="rounded-lg bg-indigo-700 px-3 py-2 text-xs font-bold text-white disabled:opacity-50"
                    >
                      {savingFederatedLabel ? 'Saving…' : activeScan.federated_label ? 'Update confirmed label' : 'Confirm for local training'}
                    </button>
                  </form>
                  {activeScan.federated_label_confirmed_at && (
                    <p className="mt-2 text-[10px] text-indigo-800">Label confirmed {activeScan.federated_label_confirmed_at}.</p>
                  )}
                </div>
              )}
              {activeScan?.model_source_url && (
                <a
                  href={activeScan.model_source_url}
                  target="_blank"
                  rel="noreferrer"
                  className="mt-3 inline-flex text-[11px] font-semibold text-blue-700 hover:text-blue-900"
                >
                  Model source, license & limitations
                </a>
              )}
              <p className="mt-3 text-[10px] leading-4 text-slate-500">
                Educational research output only. The model card’s reported performance is not independently verified; this score is not a cancer diagnosis or calibrated clinical probability.
              </p>
            </div>

            {/* Patient-reported symptom review queue */}
            <div className="bg-white border border-slate-200 rounded-xl p-4 shadow-xs">
              <div className="flex items-center justify-between mb-3">
                <h4 className="text-xs font-bold text-slate-900 uppercase tracking-wider font-heading flex items-center gap-1.5">
                  <ShieldAlert className="w-4 h-4 text-red-600" />
                  Patient-reported symptom flags
                </h4>
                <button
                  onClick={loadSummaryData}
                  className="text-[11px] text-blue-600 hover:text-blue-800 font-semibold"
                >
                  Refresh
                </button>
              </div>

              <div className="overflow-x-auto">
                <table className="w-full text-[11px] text-left text-slate-600">
                  <thead className="bg-slate-50 text-slate-700 uppercase font-bold text-[10px] border-b border-slate-200">
                    <tr>
                      <th className="px-3 py-2">Patient Name</th>
                      <th className="px-3 py-2">Reported symptom</th>
                      <th className="px-3 py-2">Severity</th>
                      <th className="px-3 py-2">Report details</th>
                      <th className="px-3 py-2">Reported at</th>
                      <th className="px-3 py-2">Action</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-slate-100">
                    {alerts.map((al) => (
                      <tr key={al.symptom_id} className="hover:bg-slate-50">
                        <td className="px-3 py-2.5 font-bold text-slate-900">
                          <span className="block">{al.patient_name || 'Name unavailable'}</span>
                          <span className="font-mono text-[10px] font-normal text-slate-500">{al.patient_id || 'ID unavailable'}</span>
                        </td>
                        <td className="px-3 py-2.5 font-medium text-slate-800">
                          {al.symptom_name}
                        </td>
                        <td className="px-3 py-2.5">
                          <span className={`font-bold ${al.severity_scale >= 7 ? 'text-red-700' : 'text-amber-700'}`}>
                            {al.severity_scale}/10
                          </span>
                          <span className="block text-[10px] text-slate-500">patient-reported</span>
                        </td>
                        <td className="max-w-44 px-3 py-2.5 text-slate-600">{al.notes || 'No notes provided'}</td>
                        <td className="whitespace-nowrap px-3 py-2.5 text-slate-600">{al.log_date || 'Time unavailable'}</td>
                        <td className="px-3 py-2.5">
                          <div className="flex flex-col items-start gap-1">
                            <button
                              onClick={() => {
                                onSelectPatient?.(al.patient_id);
                                setActiveTab('dashboard');
                              }}
                              className="font-semibold text-blue-700 hover:text-blue-900 whitespace-nowrap"
                            >
                              Open patient
                            </button>
                            <button
                              onClick={() => handleReviewAlert(al)}
                              disabled={reviewingAlertId === al.symptom_id}
                              className="font-semibold text-emerald-700 hover:text-emerald-900 disabled:opacity-50 whitespace-nowrap"
                            >
                              {reviewingAlertId === al.symptom_id ? 'Saving…' : 'Mark reviewed'}
                            </button>
                          </div>
                        </td>
                      </tr>
                    ))}
                    {alerts.length === 0 && (
                      <tr>
                        <td colSpan="6" className="text-center py-4 text-slate-400">
                          No open symptom reports meet the app’s review-flag threshold.
                        </td>
                      </tr>
                    )}
                  </tbody>
                </table>
                <p className="mt-3 text-[10px] leading-4 text-slate-500">
                  Severity flags are based on patient-entered ratings (7/10 or higher); they are not an AI risk assessment or a substitute for clinical triage.
                </p>
              </div>
            </div>
          </div>
        </div>
      </div>
      )}

      {activeTab === 'records' && (
        <section className="space-y-5 rounded-xl border border-slate-200 bg-white p-5 shadow-xs">
          <div className="flex flex-wrap items-end justify-between gap-3">
            <div>
              <h2 className="text-lg font-bold text-slate-900">Patient registry</h2>
              <p className="mt-1 text-sm text-slate-500">Select a record to load its patient-specific workspace.</p>
            </div>
            <span className="rounded-full bg-slate-100 px-3 py-1 text-xs font-semibold text-slate-600">{patients.length} records</span>
          </div>
          <label className="block max-w-md text-xs font-semibold text-slate-600">
            Search by name, patient ID, or diagnosis
            <div className="relative mt-1.5">
              <Search className="absolute left-3 top-2.5 h-4 w-4 text-slate-400" />
              <input
                value={registryQuery}
                onChange={(event) => setRegistryQuery(event.target.value)}
                placeholder="Search patient records"
                className="w-full rounded-lg border border-slate-300 bg-white py-2 pl-9 pr-3 text-sm font-normal text-slate-900"
              />
            </div>
          </label>
          <div className="overflow-x-auto rounded-lg border border-slate-200">
            <table className="w-full min-w-[680px] text-left text-sm">
              <thead className="bg-slate-50 text-xs uppercase tracking-wide text-slate-500">
                <tr>
                  <th className="px-4 py-3 font-semibold">Patient</th>
                  <th className="px-4 py-3 font-semibold">Patient ID</th>
                  <th className="px-4 py-3 font-semibold">Diagnosis</th>
                  <th className="px-4 py-3 font-semibold">Status</th>
                  <th className="px-4 py-3"><span className="sr-only">Action</span></th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {patients
                  .filter((patient) => `${patient.full_name || ''} ${patient.patient_id || ''} ${patient.diagnosis_history || ''}`.toLowerCase().includes(registryQuery.trim().toLowerCase()))
                  .map((patient) => (
                    <tr key={patient.patient_id} className={activePatient?.patient_id === patient.patient_id ? 'bg-blue-50/70' : 'hover:bg-slate-50'}>
                      <td className="px-4 py-3 font-semibold text-slate-800">{patient.full_name || 'Name unavailable'}</td>
                      <td className="px-4 py-3 font-mono text-xs text-slate-600">{patient.patient_id}</td>
                      <td className="max-w-xs truncate px-4 py-3 text-slate-600">{patient.diagnosis_history || 'Not recorded'}</td>
                      <td className="px-4 py-3 text-slate-600">{patient.status || 'Not recorded'}</td>
                      <td className="px-4 py-3 text-right">
                        <button
                          onClick={() => onSelectPatient?.(patient.patient_id)}
                          className="rounded-md px-3 py-1.5 text-xs font-semibold text-blue-700 hover:bg-blue-100"
                        >
                          {activePatient?.patient_id === patient.patient_id ? 'Selected' : 'Open patient'}
                        </button>
                      </td>
                    </tr>
                  ))}
              </tbody>
            </table>
            {patients.filter((patient) => `${patient.full_name || ''} ${patient.patient_id || ''} ${patient.diagnosis_history || ''}`.toLowerCase().includes(registryQuery.trim().toLowerCase())).length === 0 && (
              <p className="px-4 py-8 text-center text-sm text-slate-500">No patient records match this search.</p>
            )}
          </div>
        </section>
      )}

      {activeTab === 'appointments' && (
        <div className="grid grid-cols-1 gap-5 xl:grid-cols-[minmax(0,1.2fr)_minmax(320px,0.8fr)]">
          <section className="rounded-xl border border-slate-200 bg-white p-5 shadow-xs">
            <div className="mb-4 flex items-center justify-between gap-3">
              <div>
                <h3 className="text-base font-bold text-slate-900">Appointments for {activePatient?.full_name || 'selected patient'}</h3>
                <p className="mt-1 text-xs text-slate-500">Appointments are saved to the selected patient’s record.</p>
              </div>
              <span className="rounded-full bg-blue-50 px-3 py-1 text-xs font-semibold text-blue-800">
                {appointments.length} records
              </span>
            </div>
            {appointmentLoadError && <p role="alert" className="mb-3 rounded-lg bg-red-50 p-3 text-sm text-red-700">{appointmentLoadError}</p>}
            {appointments.length ? (
              <ul className="divide-y divide-slate-100">
                {appointments.map((appointment) => (
                  <li key={appointment.appointment_id} className="flex flex-wrap items-center justify-between gap-3 py-3">
                    <div>
                      <p className="font-semibold text-slate-900">{appointment.appointment_type}</p>
                      <p className="mt-0.5 text-xs text-slate-600">
                        {appointment.appointment_date} at {appointment.appointment_time}
                      </p>
                      {appointment.notes && <p className="mt-1 max-w-2xl text-xs text-slate-500">{appointment.notes}</p>}
                    </div>
                    <span className="rounded-full border border-slate-200 px-2.5 py-1 text-[10px] font-bold uppercase text-slate-600">
                      {appointmentDateHasPassed(appointment.appointment_date) ? 'Date passed' : appointment.status || 'Scheduled'}
                    </span>
                  </li>
                ))}
              </ul>
            ) : (
              <p className="rounded-lg border border-dashed border-slate-300 p-6 text-center text-sm text-slate-500">
                No appointments are recorded for this patient.
              </p>
            )}
          </section>

          <form onSubmit={handleScheduleAppointment} className="space-y-4 rounded-xl border border-slate-200 bg-white p-5 shadow-xs">
            <div>
              <h3 className="text-base font-bold text-slate-900">Schedule an appointment</h3>
              <p className="mt-1 text-xs text-slate-500">This records a visit; it does not send a notification.</p>
            </div>
            <label className="block text-xs font-semibold text-slate-700">
              Visit type
              <select
                value={appointmentType}
                onChange={(event) => setAppointmentType(event.target.value)}
                className="mt-1.5 w-full rounded-lg border border-slate-300 bg-white px-3 py-2.5 text-sm font-normal text-slate-900"
              >
                <option>Consultation</option>
                <option>Clinical follow-up</option>
                <option>Imaging review</option>
                <option>Other</option>
              </select>
            </label>
            <div className="grid grid-cols-2 gap-3">
              <label className="block text-xs font-semibold text-slate-700">
                Date
                <input type="date" required value={appointmentDate} onChange={(event) => setAppointmentDate(event.target.value)} className="mt-1.5 w-full rounded-lg border border-slate-300 px-3 py-2.5 text-sm font-normal text-slate-900" />
              </label>
              <label className="block text-xs font-semibold text-slate-700">
                Time
                <input type="time" required value={appointmentTime} onChange={(event) => setAppointmentTime(event.target.value)} className="mt-1.5 w-full rounded-lg border border-slate-300 px-3 py-2.5 text-sm font-normal text-slate-900" />
              </label>
            </div>
            <label className="block text-xs font-semibold text-slate-700">
              Notes (optional)
              <textarea rows="3" maxLength="1000" value={appointmentNotes} onChange={(event) => setAppointmentNotes(event.target.value)} className="mt-1.5 w-full rounded-lg border border-slate-300 px-3 py-2.5 text-sm font-normal text-slate-900" />
            </label>
            {appointmentError && <p role="alert" className="text-sm text-red-700">{appointmentError}</p>}
            <button type="submit" disabled={savingAppointment || !activePatient} className="w-full rounded-lg bg-blue-600 px-4 py-2.5 text-sm font-bold text-white hover:bg-blue-700 disabled:opacity-50">
              {savingAppointment ? 'Saving appointment…' : 'Save appointment'}
            </button>
          </form>
        </div>
      )}

      {activeTab === 'trials' && (
        <section className="space-y-5">
          <div className="rounded-xl border border-blue-200 bg-blue-50 p-5">
            <div className="flex items-start gap-3">
              <span className="rounded-lg bg-white p-2 text-blue-700"><Search className="h-5 w-5" /></span>
              <div>
                <h3 className="text-base font-bold text-slate-900">ClinicalTrials.gov registry search</h3>
                <p className="mt-1 max-w-4xl text-sm leading-6 text-slate-700">
                  Search public study records by a general cancer or disease term. This search does not send the selected patient’s information.
                  Enter only a disease term—never a patient name, ID, birth date, or other identifying details.
                </p>
              </div>
            </div>
            <form onSubmit={handleTrialSearch} className="mt-4 flex flex-col gap-2 sm:flex-row">
              <label className="sr-only" htmlFor="trial-condition">Cancer or disease search term</label>
              <input
                id="trial-condition"
                value={trialCondition}
                onChange={(event) => setTrialCondition(event.target.value)}
                maxLength={120}
                placeholder="e.g. glioblastoma, breast cancer, non-small cell lung cancer"
                className="min-w-0 flex-1 rounded-lg border border-slate-300 bg-white px-3 py-2.5 text-sm text-slate-900"
              />
              <button
                type="submit"
                disabled={searchingTrials || trialCondition.trim().length < 2}
                className="inline-flex items-center justify-center gap-2 rounded-lg bg-blue-700 px-4 py-2.5 text-sm font-bold text-white hover:bg-blue-800 disabled:opacity-50"
              >
                <Search className="h-4 w-4" />
                {searchingTrials ? 'Searching…' : 'Search studies'}
              </button>
            </form>
            {trialSearchError && <p role="alert" className="mt-3 text-sm font-medium text-red-700">{trialSearchError}</p>}
          </div>

          <section className="space-y-4 rounded-xl border border-slate-200 bg-white p-5 shadow-xs" aria-labelledby="trial-trends-heading">
            <div className="flex flex-wrap items-center justify-between gap-3">
              <div>
                <h3 id="trial-trends-heading" className="text-base font-bold text-slate-900">Current cancer trial trends</h3>
                <p className="mt-1 text-xs leading-5 text-slate-600">
                  Live summary of a bounded sample of recently updated ClinicalTrials.gov records.
                </p>
              </div>
              <button
                type="button"
                onClick={() => {
                  setLoadingTrialTrends(true);
                  setTrialTrendsError('');
                  setTrialTrendRefreshKey((key) => key + 1);
                }}
                disabled={loadingTrialTrends}
                className="inline-flex items-center gap-2 rounded-lg border border-slate-300 px-3 py-2 text-sm font-semibold text-slate-700 hover:bg-slate-50 disabled:opacity-50"
              >
                <RefreshCw className={`h-4 w-4 ${loadingTrialTrends ? 'animate-spin' : ''}`} />
                {loadingTrialTrends ? 'Refreshing…' : 'Refresh trends'}
              </button>
            </div>
            {trialTrendsError && (
              <p role="alert" className="rounded-lg border border-red-200 bg-red-50 p-3 text-sm text-red-700">
                {trialTrendsError}
              </p>
            )}
            {(loadingTrialTrends || (!trialTrends && !trialTrendsError)) && (
              <p role="status" className="py-4 text-sm text-slate-500">Loading current registry snapshot…</p>
            )}
            {trialTrends && (
              <>
                <div className="grid gap-3 sm:grid-cols-3">
                  <div className="rounded-lg bg-blue-50 p-3">
                    <p className="text-xs font-semibold uppercase tracking-wide text-blue-700">Records summarized</p>
                    <p className="mt-1 text-2xl font-bold text-slate-900">{trialTrends.sample_size}</p>
                    <p className="text-xs text-slate-600">of up to {trialTrends.sample_limit} recent updates</p>
                  </div>
                  <div className="rounded-lg bg-emerald-50 p-3">
                    <p className="text-xs font-semibold uppercase tracking-wide text-emerald-700">Recruiting / active</p>
                    <p className="mt-1 text-2xl font-bold text-slate-900">{trialTrends.recruiting_or_active_count}</p>
                    <p className="text-xs text-slate-600">within this sample</p>
                  </div>
                  <div className="rounded-lg bg-slate-50 p-3">
                    <p className="text-xs font-semibold uppercase tracking-wide text-slate-600">Registry matches</p>
                    <p className="mt-1 text-2xl font-bold text-slate-900">
                      {trialTrends.total_registry_matches == null ? '—' : trialTrends.total_registry_matches.toLocaleString()}
                    </p>
                    <p className="text-xs text-slate-600">matching the broad cancer query</p>
                  </div>
                </div>

                <div className="grid gap-5 lg:grid-cols-2">
                  <div>
                    <h4 className="mb-2 text-sm font-bold text-slate-800">Registry updates by month</h4>
                    {trialTrends.updates_by_month.length ? (
                      <div className="space-y-2">
                        {trialTrends.updates_by_month.slice(-8).map((item) => {
                          const maxCount = Math.max(...trialTrends.updates_by_month.map((month) => month.count), 1);
                          return (
                            <div key={item.month} className="grid grid-cols-[4.5rem_1fr_2rem] items-center gap-2 text-xs">
                              <span className="text-slate-600">{item.month}</span>
                              <div className="h-2 overflow-hidden rounded-full bg-slate-100">
                                <div className="h-full rounded-full bg-blue-600" style={{ width: `${(item.count / maxCount) * 100}%` }} />
                              </div>
                              <span className="text-right font-semibold text-slate-700">{item.count}</span>
                            </div>
                          );
                        })}
                      </div>
                    ) : <p className="text-sm text-slate-500">No valid update dates were returned.</p>}
                    <h4 className="mb-2 mt-5 text-sm font-bold text-slate-800">Recruitment status</h4>
                    <div className="flex flex-wrap gap-2">
                      {Object.entries(trialTrends.recruitment_status_counts).map(([name, count]) => (
                        <span key={name} className="rounded-full bg-slate-100 px-2.5 py-1 text-xs text-slate-700">
                          {name.replaceAll('_', ' ')} · {count}
                        </span>
                      ))}
                    </div>
                  </div>
                  <div>
                    <h4 className="mb-2 text-sm font-bold text-slate-800">Most-listed conditions</h4>
                    <div className="flex flex-wrap gap-2">
                      {trialTrends.common_listed_conditions.map(({ condition, count }) => (
                        <span key={condition} className="rounded-full bg-violet-50 px-2.5 py-1 text-xs text-violet-800">
                          {condition} · {count}
                        </span>
                      ))}
                      {!trialTrends.common_listed_conditions.length && <p className="text-sm text-slate-500">No condition labels found.</p>}
                    </div>
                    <h4 className="mb-2 mt-5 text-sm font-bold text-slate-800">Study phases in sample</h4>
                    <div className="flex flex-wrap gap-2">
                      {Object.entries(trialTrends.phase_counts).map(([phase, count]) => (
                        <span key={phase} className="rounded-full bg-amber-50 px-2.5 py-1 text-xs text-amber-800">
                          {phase.replaceAll('_', ' ')} · {count}
                        </span>
                      ))}
                      {!Object.keys(trialTrends.phase_counts).length && <p className="text-sm text-slate-500">No phase labels found.</p>}
                    </div>
                    <h4 className="mb-2 mt-5 text-sm font-bold text-slate-800">Study types in sample</h4>
                    <div className="flex flex-wrap gap-2">
                      {Object.entries(trialTrends.study_type_counts).map(([studyType, count]) => (
                        <span key={studyType} className="rounded-full bg-cyan-50 px-2.5 py-1 text-xs text-cyan-800">
                          {studyType.replaceAll('_', ' ')} · {count}
                        </span>
                      ))}
                      {!Object.keys(trialTrends.study_type_counts).length && <p className="text-sm text-slate-500">No study types reported.</p>}
                    </div>
                  </div>
                </div>

                <div>
                  <h4 className="mb-2 text-sm font-bold text-slate-800">Recently updated records</h4>
                  <ul className="divide-y divide-slate-100 rounded-lg border border-slate-200">
                    {trialTrends.recent_studies.map((study) => (
                      <li key={study.nct_id} className="flex flex-wrap items-center justify-between gap-2 px-3 py-2.5">
                        <a href={study.url} target="_blank" rel="noreferrer" className="min-w-0 text-sm font-medium text-blue-800 hover:underline">
                          {study.title}
                          <span className="ml-2 font-mono text-xs text-slate-500">{study.nct_id}</span>
                        </a>
                        <span className="shrink-0 text-xs text-slate-500">
                          {study.last_update || 'Update date unavailable'} · {study.overall_status.replaceAll('_', ' ')}
                        </span>
                      </li>
                    ))}
                  </ul>
                </div>
                <p className="text-xs leading-5 text-slate-500">
                  Source: <a href={trialTrends.source_url} target="_blank" rel="noreferrer" className="font-semibold text-blue-700 hover:underline">{trialTrends.source}</a>.
                  {' '}{trialTrends.notice}
                  {' '}Fetched {new Date(trialTrends.fetched_at).toLocaleString()}.
                </p>
              </>
            )}
          </section>

          {trialResults && (
            <div className="space-y-3">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <h4 className="text-sm font-bold text-slate-900">
                  Results for “{trialResults.condition}”
                </h4>
                <span className="text-xs text-slate-500">
                  {trialResults.total_count == null ? `${trialResults.studies.length} shown` : `${trialResults.total_count.toLocaleString()} registry records`}
                  {' · '}Showing up to {trialResults.studies.length}
                </span>
              </div>
              {trialResults.studies.length ? trialResults.studies.map((study) => (
                <article key={study.nct_id} className="rounded-xl border border-slate-200 bg-white p-4 shadow-xs">
                  <div className="flex flex-wrap items-start justify-between gap-3">
                    <div className="min-w-0">
                      <a href={study.url} target="_blank" rel="noreferrer" className="font-semibold text-blue-800 hover:text-blue-950 hover:underline">
                        {study.title}
                      </a>
                      <p className="mt-1 text-xs font-mono text-slate-500">{study.nct_id}</p>
                    </div>
                    <a href={study.url} target="_blank" rel="noreferrer" aria-label={`Open registry record ${study.nct_id}`} className="shrink-0 text-slate-500 hover:text-blue-700">
                      <ExternalLink className="h-4 w-4" />
                    </a>
                  </div>
                  <div className="mt-3 flex flex-wrap gap-2 text-[11px]">
                    <span className="rounded-full bg-slate-100 px-2.5 py-1 font-semibold text-slate-700">{study.overall_status.replaceAll('_', ' ')}</span>
                    <span className="rounded-full bg-slate-100 px-2.5 py-1 text-slate-700">{study.study_type}</span>
                    {study.phases.map((phase) => <span key={phase} className="rounded-full bg-slate-100 px-2.5 py-1 text-slate-700">{phase.replaceAll('_', ' ')}</span>)}
                    {study.last_update && <span className="px-1 py-1 text-slate-500">Updated {study.last_update}</span>}
                  </div>
                  {study.conditions.length > 0 && <p className="mt-3 text-xs text-slate-600"><b>Conditions:</b> {study.conditions.join(', ')}</p>}
                  {study.summary && <p className="mt-2 whitespace-pre-line text-sm leading-6 text-slate-700">{study.summary}</p>}
                </article>
              )) : (
                <p className="rounded-xl border border-dashed border-slate-300 bg-white p-6 text-center text-sm text-slate-500">
                  No study records were returned for this search term.
                </p>
              )}
              <p className="text-xs leading-5 text-slate-500">
                Source: <a href={trialResults.source_url} target="_blank" rel="noreferrer" className="font-semibold text-blue-700 hover:underline">{trialResults.source}</a>.
                {' '}{trialResults.notice}
              </p>
            </div>
          )}
        </section>
      )}

      {/* TAB 2: TREATMENT PLANNING & DVH */}
      {activeTab === 'treatment' && (
        <div className="space-y-6">
          <div className="flex items-center justify-between">
            <h3 className="text-base font-bold text-slate-900 font-heading">
              Radiation & Multidisciplinary Oncology Treatment Plan
            </h3>
            <button
              onClick={handleGenerateTreatment}
              className="bg-blue-600 hover:bg-blue-700 text-white font-semibold text-xs py-2 px-4 rounded-lg shadow-xs transition-all flex items-center gap-1.5"
            >
              <FileText className="w-4 h-4" /> Create Clinician Draft
            </button>
          </div>

          <DVHChart />

          {treatment ? (
            <div className="bg-white border border-slate-200 rounded-xl p-6 shadow-xs space-y-6">
              <div className="flex flex-col sm:flex-row sm:items-center justify-between border-b border-slate-200 pb-4 gap-3">
                <div>
                  <span className="text-xs font-semibold text-slate-500">Plan ID: {treatment.treatment_id}</span>
                  <label className="mt-2 block text-xs font-semibold text-slate-600">
                    Plan title
                    <input value={treatment.plan_type || ''} onChange={(event) => setTreatment({ ...treatment, plan_type: event.target.value })} className="mt-1 w-full rounded border border-slate-300 px-2 py-1.5 text-sm font-semibold text-slate-900" />
                  </label>
                </div>
                <div>
                  <span className={`px-4 py-1.5 rounded-full text-xs font-bold border ${
                    treatment.status === 'Approved' ? 'bg-emerald-100 text-emerald-800 border-emerald-300' :
                    treatment.status === 'Rejected' ? 'bg-red-100 text-red-800 border-red-300' :
                    'bg-amber-100 text-amber-800 border-amber-300'
                  }`}>
                    Status: {treatment.status}
                  </span>
                </div>
              </div>

              <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
                <div className="bg-slate-50 p-4 rounded-xl border border-slate-200">
                  <label className="text-xs font-semibold text-slate-500 uppercase">Technique</label>
                  <input value={treatment.technique || ''} onChange={(event) => setTreatment({ ...treatment, technique: event.target.value })} placeholder="Clinician entry required" className="mt-1 w-full rounded border border-slate-300 bg-white px-2.5 py-2 text-sm text-slate-900" />
                </div>
                <div className="bg-slate-50 p-4 rounded-xl border border-slate-200">
                  <label className="text-xs font-semibold text-slate-500 uppercase">Total dose (Gy)</label>
                  <input type="number" min="0.01" step="0.01" value={treatment.total_dose_gy ?? ''} onChange={(event) => setTreatment({ ...treatment, total_dose_gy: event.target.value })} placeholder="Clinician entry required" className="mt-1 w-full rounded border border-slate-300 bg-white px-2.5 py-2 text-sm text-slate-900" />
                </div>
                <div className="bg-slate-50 p-4 rounded-xl border border-slate-200">
                  <label className="text-xs font-semibold text-slate-500 uppercase">Number of fractions</label>
                  <input type="number" min="1" step="1" value={treatment.fractions ?? ''} onChange={(event) => setTreatment({ ...treatment, fractions: event.target.value })} placeholder="Clinician entry required" className="mt-1 w-full rounded border border-slate-300 bg-white px-2.5 py-2 text-sm text-slate-900" />
                </div>
                <div className="bg-slate-50 p-4 rounded-xl border border-slate-200">
                  <label className="text-xs font-semibold text-slate-500 uppercase">Schedule</label>
                  <input value={treatment.schedule || ''} onChange={(event) => setTreatment({ ...treatment, schedule: event.target.value })} placeholder="Clinician entry required" className="mt-1 w-full rounded border border-slate-300 bg-white px-2.5 py-2 text-sm text-slate-900" />
                  <label className="mt-3 block text-xs font-semibold text-slate-500 uppercase">Intent</label>
                  <input value={treatment.intent || ''} onChange={(event) => setTreatment({ ...treatment, intent: event.target.value })} placeholder="Clinician entry required" className="mt-1 w-full rounded border border-slate-300 bg-white px-2.5 py-2 text-sm text-slate-900" />
                </div>
              </div>

              <div className="bg-slate-50 border border-slate-200 p-5 rounded-xl space-y-4">
                <h5 className="text-xs font-bold text-slate-900 uppercase tracking-wider font-heading">
                  Attending Oncologist Review & Approval Actions
                </h5>
                <div>
                  <label className="block text-xs font-semibold text-slate-700 mb-1">Doctor Clinical QA Notes:</label>
                  <textarea
                    rows="2"
                    value={doctorNote}
                    onChange={(e) => setDoctorNote(e.target.value)}
                    placeholder="Enter clinical notes, OAR constraints verification, or plan adjustments..."
                    className="w-full text-xs bg-white border border-slate-300 rounded-lg p-2.5 font-medium"
                  />
                </div>
                <div>
                  <label className="block text-xs font-semibold text-slate-700 mb-1">Advice for patient slip:</label>
                  <textarea
                    rows="3"
                    maxLength={2000}
                    value={treatment.patient_instructions || ''}
                    onChange={(event) => setTreatment({ ...treatment, patient_instructions: event.target.value })}
                    placeholder="Enter the instructions and advice approved for the patient to take home."
                    className="w-full rounded-lg border border-slate-300 bg-white p-2.5 text-xs font-medium"
                  />
                  <p className="mt-1 text-[10px] text-slate-500">
                    This field appears on the patient’s printable slip. Internal clinical QA notes do not.
                  </p>
                </div>

                <div className="flex flex-wrap gap-3">
                  <button
                    type="button"
                    onClick={handleSaveTreatmentDraft}
                    disabled={savingTreatment || !treatment.treatment_id}
                    className="bg-blue-600 hover:bg-blue-700 text-white font-semibold text-xs py-2.5 px-5 rounded-lg shadow-xs transition-all disabled:opacity-50"
                  >
                    {savingTreatment ? 'Saving…' : 'Save clinician draft'}
                  </button>
                  <button
                    type="button"
                    onClick={() => handleTreatmentAction('Approved')}
                    disabled={savingTreatment}
                    className="bg-emerald-600 hover:bg-emerald-700 text-white font-semibold text-xs py-2.5 px-5 rounded-lg shadow-xs transition-all flex items-center gap-1.5 disabled:cursor-wait disabled:opacity-50"
                  >
                    <CheckCircle2 className="w-4 h-4" /> {savingTreatment ? 'Saving…' : 'Approve Treatment Plan'}
                  </button>

                  <button
                    type="button"
                    onClick={() => handleTreatmentAction('Modified')}
                    disabled={savingTreatment}
                    className="bg-amber-600 hover:bg-amber-700 text-white font-semibold text-xs py-2.5 px-5 rounded-lg shadow-xs transition-all flex items-center gap-1.5 disabled:cursor-wait disabled:opacity-50"
                  >
                    <Edit3 className="w-4 h-4" /> {savingTreatment ? 'Saving…' : 'Modify Plan & Dose Constraints'}
                  </button>

                  <button
                    type="button"
                    onClick={() => handleTreatmentAction('Rejected')}
                    disabled={savingTreatment}
                    className="bg-red-600 hover:bg-red-700 text-white font-semibold text-xs py-2.5 px-5 rounded-lg shadow-xs transition-all flex items-center gap-1.5 disabled:cursor-wait disabled:opacity-50"
                  >
                    <XCircle className="w-4 h-4" /> {savingTreatment ? 'Saving…' : 'Reject Plan'}
                  </button>
                </div>
                {treatmentActionError && (
                  <p role="alert" className="rounded-lg border border-rose-200 bg-rose-50 px-3 py-2 text-xs font-medium text-rose-800">
                    {treatmentActionError}
                  </p>
                )}
              </div>
            </div>
          ) : (
            <div className="bg-white border border-slate-200 rounded-xl p-10 text-center text-slate-500">
              <FileText className="w-12 h-12 mx-auto text-slate-300 mb-3" />
              <p className="font-semibold text-sm">No active treatment plan found.</p>
              <button
                onClick={handleGenerateTreatment}
                className="mt-3 bg-blue-600 text-white font-semibold text-xs py-2 px-4 rounded-lg shadow-xs"
              >
                Create a blank clinician draft
              </button>
            </div>
          )}
        </div>
      )}

      {/* TAB 3: AI CLINICAL COPILOT */}
      {activeTab === 'copilot' && (
        <div className="bg-white border border-slate-200 rounded-xl shadow-xs flex flex-col h-[550px]">
          <div className="p-4 border-b border-slate-200 bg-slate-50 rounded-t-xl flex items-center justify-between">
            <div className="flex items-center space-x-2">
              <Sparkles className="w-5 h-5 text-purple-600" />
              <h3 className="text-sm font-bold text-slate-900 font-heading">
                CareAI Groq Clinical Copilot (Llama-3.3 70B & RAG)
              </h3>
            </div>
            <span className="text-[11px] text-slate-500 font-medium">NCCN / ASCO / ASTRO Guidelines Active</span>
          </div>

          <div className="flex-1 p-4 overflow-y-auto space-y-4">
            {chatMessages.map((msg, idx) => (
              <div
                key={idx}
                className={`flex ${msg.role === 'user' ? 'justify-end' : 'justify-start'}`}
              >
                <div
                  className={`max-w-[80%] rounded-2xl px-4 py-3 text-xs font-medium ${
                    msg.role === 'user'
                      ? 'bg-blue-600 text-white rounded-br-none'
                      : 'bg-slate-100 text-slate-800 rounded-bl-none border border-slate-200'
                  }`}
                >
                  <p className="whitespace-pre-wrap leading-relaxed">{msg.content}</p>
                </div>
              </div>
            ))}
            {chatLoading && (
              <div className="flex justify-start">
                <div className="bg-slate-100 text-slate-600 text-xs px-4 py-2.5 rounded-2xl rounded-bl-none border border-slate-200 flex items-center gap-2">
                  <RefreshCw className="w-3.5 h-3.5 animate-spin text-purple-600" />
                  Analyzing clinical vector DB & Groq LLM...
                </div>
              </div>
            )}
          </div>

          <form onSubmit={handleSendMessage} className="p-4 border-t border-slate-200 bg-slate-50 rounded-b-xl flex gap-3">
            <input
              type="text"
              value={inputMsg}
              onChange={(e) => setInputMsg(e.target.value)}
              placeholder="Ask Groq Copilot (e.g. 'What are standard NCCN radiation dose limits for Glioblastoma?')"
              className="flex-1 text-xs bg-white border border-slate-300 rounded-xl px-4 py-3 font-medium focus:ring-2 focus:ring-purple-500"
            />
            <button
              type="submit"
              disabled={chatLoading || !inputMsg.trim()}
              className="bg-purple-600 hover:bg-purple-700 text-white px-5 py-3 rounded-xl font-semibold text-xs transition-colors flex items-center gap-1.5 disabled:opacity-50"
            >
              <Send className="w-4 h-4" /> Send
            </button>
          </form>
        </div>
      )}
    </div>
  );
}
