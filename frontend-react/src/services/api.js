import axios from 'axios';

const API_BASE_URL = 'http://127.0.0.1:8000/api/v1';

const api = axios.create({
  baseURL: API_BASE_URL,
  headers: {
    'Content-Type': 'application/json',
  },
});

api.interceptors.request.use((config) => {
  const token = sessionStorage.getItem('careai-access-token');
  if (token) {
    config.headers.Authorization = `Bearer ${token}`;
  }
  return config;
});

api.interceptors.response.use(
  (response) => response,
  (error) => {
    const requestUrl = error.config?.url || '';
    if (
      error.response?.status === 401 &&
      sessionStorage.getItem('careai-access-token') &&
      !requestUrl.includes('/auth/')
    ) {
      sessionStorage.removeItem('careai-demo-session');
      sessionStorage.removeItem('careai-access-token');
      window.dispatchEvent(new Event('careai-session-expired'));
    }
    return Promise.reject(error);
  }
);

// Patients API
export const getPatients = async () => (await api.get('/patients')).data;
export const getPatient = async (patientId) => (await api.get(`/patients/${patientId}`)).data;
export const createPatient = async (data) => (await api.post('/patients', data)).data;
export const updatePatient = async (patientId, data) => (await api.put(`/patients/${patientId}`, data)).data;
export const requestPhoneOtp = async (phone, role) => (await api.post('/auth/request-otp', { phone, role })).data;
export const verifyPhoneOtp = async (phone, role, code) => (await api.post('/auth/verify-otp', { phone, role, code })).data;
export const logoutSession = async () => (await api.post('/auth/logout')).data;

// Scans API
export const getScans = async (patientId) => (await api.get(`/scans/${patientId}`)).data;
export const confirmFederatedScanLabel = async (scanId, label) =>
  (await api.put(`/scans/${encodeURIComponent(scanId)}/federated-label`, { label })).data;
export const getFederatedScanTrainingSummary = async () =>
  (await api.get('/scans/federated-training/summary')).data;
export const uploadScan = async (formData) => {
  return (await api.post('/scans/upload', formData, {
    headers: { 'Content-Type': 'multipart/form-data' },
  })).data;
};
export const getPacsStudies = async (patientId) =>
  (await api.get(`/pacs/patients/${encodeURIComponent(patientId)}/studies`)).data;
export const getPacsSeries = async (patientId, studyUid) =>
  (await api.get(`/pacs/patients/${encodeURIComponent(patientId)}/studies/${encodeURIComponent(studyUid)}/series`)).data;
export const getPacsInstances = async (patientId, studyUid, seriesUid) =>
  (await api.get(`/pacs/patients/${encodeURIComponent(patientId)}/studies/${encodeURIComponent(studyUid)}/series/${encodeURIComponent(seriesUid)}/instances`)).data;
export const getPacsInstance = async (patientId, studyUid, seriesUid, instanceUid) => {
  try {
    return (await api.get(
      `/pacs/patients/${encodeURIComponent(patientId)}/studies/${encodeURIComponent(studyUid)}/series/${encodeURIComponent(seriesUid)}/instances/${encodeURIComponent(instanceUid)}`,
      { responseType: 'blob' }
    )).data;
  } catch (error) {
    if (error.response?.data instanceof Blob) {
      const text = await error.response.data.text();
      try {
        error.response.data = JSON.parse(text);
      } catch (parseError) {
        if (!(parseError instanceof SyntaxError)) throw parseError;
        error.response.data = { detail: text || 'Could not retrieve the DICOM instance.' };
      }
    }
    throw error;
  }
};

// Treatments API
export const getTreatment = async (patientId) => (await api.get(`/treatments/${patientId}`)).data;
export const generateTreatment = async (data) => (await api.post('/treatments/generate', data)).data;
export const saveTreatmentDraft = async (treatmentId, data) => (await api.put(`/treatments/${treatmentId}/draft`, data)).data;
export const updateTreatmentStatus = async (treatmentId, data) => (await api.put(`/treatments/${treatmentId}/status`, data)).data;

// Symptoms & Daily Care API
export const getSymptoms = async (patientId) => (await api.get(`/symptoms/${patientId}`)).data;
export const getDoctorAlerts = async () => (await api.get('/symptoms/alerts/all')).data;
export const reviewDoctorAlert = async (symptomId) => (await api.post(`/symptoms/alerts/${symptomId}/review`)).data;
export const getCarePlan = async (patientId) => (await api.get(`/symptoms/care-plan/${patientId}`)).data;
export const logSymptom = async (data) => (await api.post('/symptoms', data)).data;

// Appointments API
export const getAppointments = async (patientId) => (await api.get(`/appointments/${patientId}`)).data;
export const getAllAppointments = async () => (await api.get('/appointments')).data;
export const scheduleAppointment = async (data) => (await api.post('/appointments', data)).data;
export const searchClinicalTrials = async (condition, pageSize = 10) =>
  (await api.post('/clinical-trials/search', { condition, page_size: pageSize })).data;
export const getClinicalTrialTrends = async () =>
  (await api.get('/clinical-trials/trends')).data;
export const runFederatedAnalytics = async () =>
  (await api.post('/federated-analytics/simulate')).data;
export const getFederatedTasks = async () =>
  (await api.get('/federated-learning/tasks')).data;
export const getFederatedSites = async () =>
  (await api.get('/federated-learning/sites')).data;
export const enrollFederatedSite = async (siteName) =>
  (await api.post('/federated-learning/sites', { site_name: siteName })).data;
export const updateFederatedSite = async (siteId, status) =>
  (await api.patch(`/federated-learning/sites/${encodeURIComponent(siteId)}`, { status })).data;
export const rotateFederatedSiteToken = async (siteId) =>
  (await api.post(`/federated-learning/sites/${encodeURIComponent(siteId)}/rotate-token`)).data;
export const getFederatedRounds = async () =>
  (await api.get('/federated-learning/rounds')).data;
export const startFederatedRound = async (data) =>
  (await api.post('/federated-learning/rounds', data)).data;
export const runFederatedDemoRound = async (data) =>
  (await api.post('/federated-learning/demo-round', data)).data;
export const getFederatedModels = async () =>
  (await api.get('/federated-learning/models')).data;
export const getFederatedBenchmarks = async () =>
  (await api.get('/federated-learning/benchmark')).data;
export const runFederatedBenchmark = async (data) =>
  (await api.post('/federated-learning/benchmark', data)).data;

// System & Admin API
export const getSystemSummary = async () => (await api.get('/system/summary')).data;
export const getIntegrations = async () => (await api.get('/system/integrations')).data;
export const getAuditLogs = async () => (await api.get('/system/audit-logs')).data;

// AI Chat Copilot API
export const sendDoctorChat = async (messages, patientId, diagnosisContext) => {
  return (await api.post('/chat/doctor', {
    messages,
    patient_id: patientId,
    diagnosis_context: diagnosisContext,
  })).data;
};

export const sendPatientChat = async (messages, patientId, diagnosisSummary) => {
  return (await api.post('/chat/patient', {
    messages,
    patient_id: patientId,
    diagnosis_summary: diagnosisSummary,
  })).data;
};

export default api;
