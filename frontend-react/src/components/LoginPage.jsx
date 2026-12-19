import React, { useState } from 'react';
import { Activity, ArrowLeft, Phone, ShieldCheck, Stethoscope } from 'lucide-react';
import { requestPhoneOtp, verifyPhoneOtp } from '../services/api';

export default function LoginPage({ onSignIn }) {
  const [phone, setPhone] = useState('');
  const [role, setRole] = useState('patient');
  const [otp, setOtp] = useState('');
  const [otpSent, setOtpSent] = useState(false);
  const [error, setError] = useState('');
  const [submitting, setSubmitting] = useState(false);
  const [demoCode, setDemoCode] = useState('');

  const requestOtp = async (event) => {
    event.preventDefault();
    if (!/^\+[1-9]\d{7,14}$/.test(phone.replace(/[\s()-]/g, ''))) {
      setError('Enter a valid phone number, including country code when needed.');
      return;
    }

    setError('');
    setSubmitting(true);
    try {
      const result = await requestPhoneOtp(phone, role);
      setPhone(result.phone);
      setDemoCode(result.demo ? result.demo_code : '');
      setOtpSent(true);
      setOtp('');
    } catch (requestError) {
      setError(requestError.response?.data?.detail || 'Could not send OTP. Check your connection and try again.');
    } finally {
      setSubmitting(false);
    }
  };

  const verifyOtp = async (event) => {
    event.preventDefault();
    setError('');
    setSubmitting(true);
    try {
      const account = await verifyPhoneOtp(phone, role, otp);
      onSignIn(account);
    } catch (verifyError) {
      setError(verifyError.response?.data?.detail || 'Could not verify OTP. Check the code and try again.');
    } finally {
      setSubmitting(false);
    }
  };

  const resendOtp = async () => {
    setError('');
    setSubmitting(true);
    try {
      await requestPhoneOtp(phone, role);
      setOtp('');
    } catch (requestError) {
      setError(requestError.response?.data?.detail || 'Could not resend OTP. Please try again.');
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <main className="login-page min-h-screen flex items-center justify-center p-5">
      <section className="login-card w-full max-w-md rounded-2xl p-7 sm:p-9 shadow-2xl">
        <div className="flex items-center gap-3 mb-8">
          <span className="p-3 rounded-xl bg-blue-600 text-white"><Stethoscope className="w-6 h-6" /></span>
          <div>
            <h1 className="font-heading text-lg font-bold">CareAI Oncology</h1>
            <p className="text-xs text-slate-400">Clinical workspace</p>
          </div>
        </div>

        <h2 className="text-2xl font-bold font-heading">Sign in with your phone</h2>
        <p className="text-sm text-slate-400 mt-1 mb-6">Choose your workspace and verify your phone with a text message code.</p>

        <div className="mb-5 rounded-xl border border-amber-500/40 bg-amber-500/10 p-3 text-xs leading-5 text-amber-200">
          Local demo accounts (no SMS): Patient <b>+1 555 019 2834</b> / OTP <b>123456</b>; Doctor <b>+1 555 234 5678</b> / OTP <b>654321</b>. These fixed codes are for local demonstration only, not secure authentication. Other accounts need Twilio Verify.
        </div>

        {!otpSent ? (
          <form onSubmit={requestOtp} className="space-y-4">
            <fieldset className="grid grid-cols-2 gap-2">
              <legend className="mb-2 text-sm font-medium text-slate-300">I am signing in as</legend>
              {[
                { value: 'patient', label: 'Patient' },
                { value: 'doctor', label: 'Doctor' }
              ].map((option) => (
                <button
                  key={option.value}
                  type="button"
                  onClick={() => setRole(option.value)}
                  aria-pressed={role === option.value}
                  className={`rounded-lg border px-3 py-2.5 text-sm font-semibold transition-colors ${
                    role === option.value
                      ? 'border-blue-500 bg-blue-500/15 text-blue-200'
                      : 'border-slate-700 bg-slate-950 text-slate-400 hover:text-white'
                  }`}
                >
                  {option.label}
                </button>
              ))}
            </fieldset>

            <label className="block text-sm font-medium text-slate-300">
              Phone number
              <span className="relative mt-1.5 block">
                <Phone className="absolute left-3 top-3 w-4 h-4 text-slate-500" />
                <input
                  type="tel"
                  value={phone}
                  onChange={(event) => setPhone(event.target.value)}
                  autoComplete="tel"
                  placeholder="+1 555 019 2834"
                  required
                  className="w-full rounded-lg border border-slate-700 bg-slate-950 py-2.5 pl-9 pr-3 text-sm text-white outline-none focus:border-blue-500"
                />
              </span>
            </label>
            <p className="text-[11px] text-slate-500">
              Enter your phone in international format (for example, +15550192834).
            </p>
            {error && <p role="alert" className="text-sm text-red-300">{error}</p>}
            <button type="submit" disabled={submitting} className="w-full rounded-lg bg-blue-600 px-4 py-2.5 text-sm font-bold text-white hover:bg-blue-500 transition-colors disabled:opacity-60">
              {submitting ? 'Sending OTP…' : 'Send OTP'}
            </button>
          </form>
        ) : (
          <form onSubmit={verifyOtp} className="space-y-4">
            <div className="rounded-lg border border-slate-700 bg-slate-950 p-3 text-sm text-slate-300">
              {demoCode ? (
                <>Demo OTP for <b className="text-white">{phone}</b>: <b className="text-emerald-300">{demoCode}</b>. No SMS was sent.</>
              ) : (
                <>Enter the SMS code sent to <b className="text-white">{phone}</b></>
              )}
            </div>
            <label className="block text-sm font-medium text-slate-300">
              One-time password
              <input
                type="text"
                inputMode="numeric"
                autoComplete="one-time-code"
                pattern="[0-9]{6}"
                maxLength={6}
                value={otp}
                onChange={(event) => setOtp(event.target.value.replace(/\D/g, '').slice(0, 6))}
                placeholder="6-digit code"
                required
                className="mt-1.5 w-full rounded-lg border border-slate-700 bg-slate-950 px-3 py-2.5 text-center text-lg tracking-[0.4em] text-white outline-none focus:border-blue-500"
              />
            </label>
            {error && <p role="alert" className="text-sm text-red-300">{error}</p>}
            <button type="submit" disabled={submitting} className="w-full rounded-lg bg-blue-600 px-4 py-2.5 text-sm font-bold text-white hover:bg-blue-500 transition-colors disabled:opacity-60">
              {submitting ? 'Verifying…' : 'Verify and continue'}
            </button>
            <button type="button" disabled={submitting} onClick={resendOtp} className="w-full py-2 text-sm text-blue-300 hover:text-blue-200 disabled:opacity-60">
              Resend OTP
            </button>
            <button type="button" onClick={() => { setOtpSent(false); setError(''); }} className="w-full inline-flex items-center justify-center gap-2 py-2 text-sm text-slate-400 hover:text-white">
              <ArrowLeft className="w-4 h-4" /> Change phone number
            </button>
          </form>
        )}

        <div className="mt-6 flex items-center gap-2 text-[11px] text-slate-500">
          {otpSent ? <ShieldCheck className="w-3.5 h-3.5" /> : <Activity className="w-3.5 h-3.5" />}
          Your session is limited to this browser tab
        </div>
      </section>
    </main>
  );
}
