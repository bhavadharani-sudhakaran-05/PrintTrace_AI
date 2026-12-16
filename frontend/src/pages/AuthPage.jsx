import React, { useEffect, useState } from 'react';
import {
  Mail,
  Lock,
  Eye,
  EyeOff,
  ArrowRight,
  UserPlus,
  LogIn,
  User,
  Target,
  Search,
  ShieldCheck,
  Loader2,
  Building2,
  KeyRound,
  X,
  AlertCircle
} from 'lucide-react';
import { api } from '../api/client';

export default function AuthPage({ onAuthenticated, initialError = '' }) {
  const [mode, setMode] = useState('login'); // 'login' | 'register' | 'verify' | 'forgot'
  const [showPassword, setShowPassword] = useState(false);
  const [rememberMe, setRememberMe] = useState(true);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState(initialError);
  const [infoMsg, setInfoMsg] = useState('');
  const [providers, setProviders] = useState({
    google: false,
    github: false,
    smtp: false,
    googleCallbackUrl: 'http://localhost:5000/api/auth/google/callback',
    githubCallbackUrl: 'http://localhost:5000/api/auth/github/callback'
  });
  const [oauthSetupModal, setOauthSetupModal] = useState(null); // 'Google' | 'GitHub' | null

  // Form fields (empty by default so real user credentials are entered)
  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [fullName, setFullName] = useState('');
  const [plantName, setPlantName] = useState('');
  const [confirmPassword, setConfirmPassword] = useState('');
  const [otpCode, setOtpCode] = useState('');
  const [resetSent, setResetSent] = useState(false);
  const [newPassword, setNewPassword] = useState('');

  useEffect(() => {
    api.getAuthProviders().then(setProviders).catch(() => {});
  }, []);

  useEffect(() => {
    if (initialError) setError(initialError);
  }, [initialError]);

  const switchMode = (nextMode) => {
    setMode(nextMode);
    setError('');
    setInfoMsg('');
    setOtpCode('');
    setResetSent(false);
  };

  const handleSubmit = async (e) => {
    e.preventDefault();
    setError('');
    setInfoMsg('');
    setLoading(true);

    try {
      if (mode === 'login') {
        const res = await api.login({ email, password });
        onAuthenticated(res, rememberMe);
      } else if (mode === 'register') {
        if (password !== confirmPassword) {
          throw new Error('Passwords do not match.');
        }
        const res = await api.register({
          full_name: fullName,
          email,
          password,
          plant_name: plantName || 'Tiruppur Textile Unit A'
        });
        if (res.requiresVerification) {
          setMode('verify');
          setInfoMsg(res.message || `Verification code sent to ${email}`);
        } else {
          onAuthenticated(res, rememberMe);
        }
      } else if (mode === 'verify') {
        const res = await api.verifyEmail({ email, code: otpCode });
        onAuthenticated(res, rememberMe);
      } else if (mode === 'forgot') {
        if (!resetSent) {
          const res = await api.forgotPassword(email);
          setResetSent(true);
          setInfoMsg(res.message);
        } else {
          const res = await api.resetPassword({
            email,
            code: otpCode,
            newPassword
          });
          setMode('login');
          setPassword('');
          setInfoMsg(res.message);
        }
      }
    } catch (err) {
      if (err.message?.toLowerCase().includes('verify your email')) {
        setMode('verify');
      }
      setError(err.message);
    } finally {
      setLoading(false);
    }
  };

  const handleOAuthClick = (providerName) => {
    setError('');
    if (providerName === 'Google') {
      if (providers.google) {
        window.location.href = 'http://localhost:5000/api/auth/google';
      } else {
        setOauthSetupModal('Google');
      }
    } else if (providerName === 'GitHub') {
      if (providers.github) {
        window.location.href = 'http://localhost:5000/api/auth/github';
      } else {
        setOauthSetupModal('GitHub');
      }
    }
  };

  const handleResendOtp = async () => {
    setError('');
    setInfoMsg('');
    try {
      const res = await api.resendCode(email);
      setInfoMsg(res.message);
    } catch (err) {
      setError(err.message);
    }
  };

  return (
    <div className="min-h-screen bg-gradient-to-br from-[#EFEFFB] via-[#E8E6FA] to-[#DCD7F8] flex items-center justify-center p-4 sm:p-6">
      <div className="max-w-5xl w-full bg-white rounded-3xl shadow-[0_24px_70px_-15px_rgba(37,29,92,0.22)] border border-white/80 overflow-hidden grid grid-cols-1 lg:grid-cols-12">
        {/* Left Showcase Panel */}
        <div className="lg:col-span-6 relative bg-[#F4F3FC] p-7 sm:p-9 flex flex-col justify-between min-h-[540px] overflow-hidden">
          <img
            src="/images/auth-showcase.jpg"
            alt=""
            className="pointer-events-none absolute inset-0 w-full h-full object-cover object-right-bottom opacity-95"
          />
          <div
            className="pointer-events-none absolute inset-0"
            style={{
              background:
                'radial-gradient(circle at 22% 28%, rgba(248,248,255,0.96) 0%, rgba(245,243,255,0.88) 46%, rgba(240,237,255,0.35) 75%, rgba(25,20,66,0.18) 100%)'
            }}
          />

          <div className="relative z-10 space-y-5">
            <div className="flex items-center gap-3">
              <div className="shrink-0">
                <svg width="52" height="44" viewBox="0 0 56 48" fill="none" xmlns="http://www.w3.org/2000/svg">
                  <path
                    d="M17 7L10 13L5 10L9 21H14V40H35"
                    stroke="#1E1B4B"
                    strokeWidth="2.6"
                    strokeLinecap="round"
                    strokeLinejoin="round"
                  />
                  <path
                    d="M17 7C19.5 10.5 24 11.5 28 7L35 13L40 10L36 21H31"
                    stroke="#1E1B4B"
                    strokeWidth="2.6"
                    strokeLinecap="round"
                    strokeLinejoin="round"
                  />
                  <circle cx="32" cy="28" r="9.5" stroke="#7344EC" strokeWidth="3" fill="white" />
                  <path d="M39 35L46 42" stroke="#7344EC" strokeWidth="3.6" strokeLinecap="round" />
                </svg>
              </div>
              <div>
                <div className="text-2xl font-extrabold tracking-tight leading-none">
                  <span className="text-[#19163A]">PrintTrace </span>
                  <span className="text-[#7344EC]">AI</span>
                </div>
                <div className="text-xs text-slate-600 font-medium mt-1">
                  Detect • Investigate • Improve
                </div>
              </div>
            </div>

            <div className="pt-1">
              <h1 className="text-2xl sm:text-[27px] font-extrabold text-[#19163A] leading-tight">
                AI-Powered Root Cause
                <br />
                Investigation for
                <br />
                <span className="text-[#6D3AED]">Textile Printing Failures</span>
              </h1>
              <p className="text-xs sm:text-[13px] text-slate-700 mt-2.5 max-w-xs leading-relaxed font-medium">
                Detect defects, find why they happen, and get smart solutions for better quality.
              </p>
            </div>

            <div className="space-y-3 pt-1">
              <div className="flex items-start gap-3">
                <div className="w-8 h-8 rounded-full bg-[#ECE5FF] text-[#6D3AED] flex items-center justify-center shrink-0">
                  <Target className="w-4 h-4" />
                </div>
                <div>
                  <div className="text-xs font-bold text-[#19163A]">Detect Printing Defects</div>
                  <div className="text-[11px] text-slate-600">(Cracking, Bleeding, Fading...)</div>
                </div>
              </div>

              <div className="flex items-start gap-3">
                <div className="w-8 h-8 rounded-full bg-[#ECE5FF] text-[#6D3AED] flex items-center justify-center shrink-0">
                  <Search className="w-4 h-4" />
                </div>
                <div>
                  <div className="text-xs font-bold text-[#19163A]">Investigate Root Causes</div>
                  <div className="text-[11px] text-slate-600">(using AI &amp; Production Data)</div>
                </div>
              </div>

              <div className="flex items-start gap-3">
                <div className="w-8 h-8 rounded-full bg-[#ECE5FF] text-[#6D3AED] flex items-center justify-center shrink-0">
                  <ShieldCheck className="w-4 h-4" />
                </div>
                <div>
                  <div className="text-xs font-bold text-[#19163A]">Get Corrective Actions</div>
                  <div className="text-[11px] text-slate-600">&amp; Improve Quality</div>
                </div>
              </div>
            </div>
          </div>

          <div className="relative z-10 pt-10">
            <p className="text-sm font-medium italic text-white drop-shadow-[0_2px_6px_rgba(0,0,0,0.65)]">
              Smarter Textile Quality. A Better Tomorrow.
            </p>
          </div>
        </div>

        {/* Right Form Card */}
        <div className="lg:col-span-6 bg-white p-7 sm:p-10 flex flex-col justify-center">
          {/* Login / Register Pill Toggle */}
          <div className="bg-[#F5F6FB] border border-slate-200/70 rounded-xl p-1 grid grid-cols-2 gap-1 mb-7">
            <button
              type="button"
              onClick={() => switchMode('login')}
              className={`py-2.5 rounded-lg text-xs font-bold flex items-center justify-center gap-2 transition ${
                mode === 'login' || mode === 'forgot'
                  ? 'bg-gradient-to-r from-[#6D3AED] to-[#8353F6] text-white shadow-md shadow-purple-500/25'
                  : 'text-slate-600 hover:text-slate-900'
              }`}
            >
              <LogIn className="w-4 h-4" />
              Login
            </button>
            <button
              type="button"
              onClick={() => switchMode('register')}
              className={`py-2.5 rounded-lg text-xs font-bold flex items-center justify-center gap-2 transition ${
                mode === 'register' || mode === 'verify'
                  ? 'bg-gradient-to-r from-[#6D3AED] to-[#8353F6] text-white shadow-md shadow-purple-500/25'
                  : 'text-slate-600 hover:text-slate-900'
              }`}
            >
              <UserPlus className="w-4 h-4" />
              Register
            </button>
          </div>

          <div className="text-center mb-6">
            <h2 className="text-2xl font-bold text-slate-800">
              {mode === 'login' && 'Welcome Back!'}
              {mode === 'register' && 'Create Account'}
              {mode === 'verify' && 'Verify Your Email'}
              {mode === 'forgot' && 'Reset Password'}
            </h2>
            <p className="text-xs text-slate-500 mt-1">
              {mode === 'login' && (
                <>
                  Sign in to continue to <span className="font-semibold text-[#6D3AED]">PrintTrace AI</span>
                </>
              )}
              {mode === 'register' && (
                <>
                  Register with your real email to access <span className="font-semibold text-[#6D3AED]">PrintTrace AI</span>
                </>
              )}
              {mode === 'verify' && `Enter the 6-digit verification code sent to ${email}`}
              {mode === 'forgot' && 'Recover your PrintTrace AI account via email code'}
            </p>
          </div>

          <form onSubmit={handleSubmit} className="space-y-3.5">
            {mode === 'register' && (
              <>
                <div className="relative">
                  <User className="w-4 h-4 text-[#4338CA] absolute left-3.5 top-1/2 -translate-y-1/2" />
                  <input
                    type="text"
                    required
                    value={fullName}
                    onChange={(e) => setFullName(e.target.value)}
                    placeholder="Enter your full name"
                    className="w-full pl-10 pr-4 py-2.5 text-xs bg-[#FAFBFD] border border-slate-200 rounded-xl focus:outline-none focus:ring-2 focus:ring-purple-500/30 focus:border-purple-400"
                  />
                </div>
                <div className="relative">
                  <Building2 className="w-4 h-4 text-[#4338CA] absolute left-3.5 top-1/2 -translate-y-1/2" />
                  <input
                    type="text"
                    value={plantName}
                    onChange={(e) => setPlantName(e.target.value)}
                    placeholder="Factory / Plant name (optional)"
                    className="w-full pl-10 pr-4 py-2.5 text-xs bg-[#FAFBFD] border border-slate-200 rounded-xl focus:outline-none focus:ring-2 focus:ring-purple-500/30 focus:border-purple-400"
                  />
                </div>
              </>
            )}

            {mode !== 'verify' && (
              <div className="relative">
                <Mail className="w-4 h-4 text-[#4338CA] absolute left-3.5 top-1/2 -translate-y-1/2" />
                <input
                  type="email"
                  required
                  value={email}
                  onChange={(e) => setEmail(e.target.value)}
                  placeholder="Enter your email address"
                  className="w-full pl-10 pr-4 py-2.5 text-xs bg-[#FAFBFD] border border-slate-200 rounded-xl focus:outline-none focus:ring-2 focus:ring-purple-500/30 focus:border-purple-400"
                />
              </div>
            )}

            {(mode === 'login' || mode === 'register') && (
              <div className="relative">
                <Lock className="w-4 h-4 text-[#4338CA] absolute left-3.5 top-1/2 -translate-y-1/2" />
                <input
                  type={showPassword ? 'text' : 'password'}
                  required
                  value={password}
                  onChange={(e) => setPassword(e.target.value)}
                  placeholder="Enter your password"
                  className="w-full pl-10 pr-10 py-2.5 text-xs bg-[#FAFBFD] border border-slate-200 rounded-xl focus:outline-none focus:ring-2 focus:ring-purple-500/30 focus:border-purple-400"
                />
                <button
                  type="button"
                  onClick={() => setShowPassword((s) => !s)}
                  className="absolute right-3.5 top-1/2 -translate-y-1/2 text-slate-400 hover:text-slate-600"
                  aria-label="Toggle password visibility"
                >
                  {showPassword ? <Eye className="w-4 h-4" /> : <EyeOff className="w-4 h-4" />}
                </button>
              </div>
            )}

            {mode === 'register' && (
              <div className="relative">
                <Lock className="w-4 h-4 text-[#4338CA] absolute left-3.5 top-1/2 -translate-y-1/2" />
                <input
                  type={showPassword ? 'text' : 'password'}
                  required
                  value={confirmPassword}
                  onChange={(e) => setConfirmPassword(e.target.value)}
                  placeholder="Confirm your password"
                  className="w-full pl-10 pr-4 py-2.5 text-xs bg-[#FAFBFD] border border-slate-200 rounded-xl focus:outline-none focus:ring-2 focus:ring-purple-500/30 focus:border-purple-400"
                />
              </div>
            )}

            {(mode === 'verify' || (mode === 'forgot' && resetSent)) && (
              <div className="relative">
                <KeyRound className="w-4 h-4 text-[#4338CA] absolute left-3.5 top-1/2 -translate-y-1/2" />
                <input
                  type="text"
                  required
                  maxLength={6}
                  value={otpCode}
                  onChange={(e) => setOtpCode(e.target.value)}
                  placeholder="Enter 6-digit verification code"
                  className="w-full pl-10 pr-4 py-2.5 text-xs tracking-widest font-semibold bg-[#FAFBFD] border border-slate-200 rounded-xl focus:outline-none focus:ring-2 focus:ring-purple-500/30 focus:border-purple-400"
                />
              </div>
            )}

            {mode === 'forgot' && resetSent && (
              <div className="relative">
                <Lock className="w-4 h-4 text-[#4338CA] absolute left-3.5 top-1/2 -translate-y-1/2" />
                <input
                  type="password"
                  required
                  value={newPassword}
                  onChange={(e) => setNewPassword(e.target.value)}
                  placeholder="Enter new password (min 6 chars)"
                  className="w-full pl-10 pr-4 py-2.5 text-xs bg-[#FAFBFD] border border-slate-200 rounded-xl focus:outline-none focus:ring-2 focus:ring-purple-500/30 focus:border-purple-400"
                />
              </div>
            )}

            {mode === 'login' && (
              <div className="flex items-center justify-between text-xs pt-0.5">
                <label className="inline-flex items-center gap-2 text-slate-600 cursor-pointer">
                  <input
                    type="checkbox"
                    checked={rememberMe}
                    onChange={(e) => setRememberMe(e.target.checked)}
                    className="rounded border-slate-300 text-brand-purple focus:ring-purple-500"
                  />
                  Remember Me
                </label>
                <button
                  type="button"
                  onClick={() => switchMode('forgot')}
                  className="text-[#6D3AED] hover:underline font-medium"
                >
                  Forgot Password?
                </button>
              </div>
            )}

            {error && (
              <div className="text-xs text-rose-600 bg-rose-50 border border-rose-200 rounded-xl px-3 py-2 flex items-start gap-2">
                <AlertCircle className="w-4 h-4 shrink-0 mt-0.5" />
                <span>{error}</span>
              </div>
            )}
            {infoMsg && (
              <div className="text-xs text-indigo-700 bg-indigo-50 border border-indigo-200 rounded-xl px-3 py-2">
                {infoMsg}
              </div>
            )}

            <button
              type="submit"
              disabled={loading}
              className="w-full py-3 rounded-xl bg-gradient-to-r from-[#6D3AED] to-[#8353F6] hover:from-[#5C2CE0] hover:to-[#6D3AED] text-white text-xs font-bold shadow-md shadow-purple-500/30 flex items-center justify-center gap-2 transition disabled:opacity-60"
            >
              {loading ? (
                <Loader2 className="w-4 h-4 animate-spin" />
              ) : (
                <>
                  <span>
                    {mode === 'login' && 'Login'}
                    {mode === 'register' && 'Create Account'}
                    {mode === 'verify' && 'Verify Email'}
                    {mode === 'forgot' && (resetSent ? 'Update Password' : 'Send Reset Code')}
                  </span>
                  <ArrowRight className="w-4 h-4" />
                </>
              )}
            </button>

            {mode === 'verify' && (
              <button
                type="button"
                onClick={handleResendOtp}
                className="w-full text-center text-xs text-[#6D3AED] font-medium hover:underline pt-1"
              >
                Resend verification code
              </button>
            )}
          </form>

          {/* Divider */}
          <div className="relative my-5 text-center">
            <div className="absolute inset-0 flex items-center">
              <div className="w-full border-t border-slate-200" />
            </div>
            <span className="relative bg-white px-3 text-[11px] text-slate-400">
              or continue with
            </span>
          </div>

          {/* Real Google & GitHub OAuth buttons */}
          <div className="grid grid-cols-2 gap-3">
            <button
              type="button"
              onClick={() => handleOAuthClick('Google')}
              className="py-2.5 px-3 rounded-xl border border-slate-200 hover:bg-slate-50 text-xs font-semibold text-slate-700 flex items-center justify-center gap-2 transition"
            >
              <svg className="w-4 h-4" viewBox="0 0 24 24">
                <path
                  fill="#EA4335"
                  d="M12 10.2v3.9h5.4c-.2 1.3-1.5 3.8-5.4 3.8-3.3 0-6-2.7-6-6s2.7-6 6-6c1.9 0 3.1.8 3.8 1.5l2.6-2.5C16.8 3.4 14.6 2.5 12 2.5 6.8 2.5 2.5 6.8 2.5 12s4.3 9.5 9.5 9.5c5.5 0 9.1-3.9 9.1-9.3 0-.6-.1-1.1-.2-1.6H12z"
                />
              </svg>
              Continue with Google
            </button>

            <button
              type="button"
              onClick={() => handleOAuthClick('GitHub')}
              className="py-2.5 px-3 rounded-xl border border-slate-200 hover:bg-slate-50 text-xs font-semibold text-slate-700 flex items-center justify-center gap-2 transition"
            >
              <svg className="w-4 h-4 text-slate-800" fill="currentColor" viewBox="0 0 24 24">
                <path d="M12 2C6.48 2 2 6.58 2 12.23c0 4.52 2.87 8.35 6.84 9.7.5.09.68-.22.68-.49 0-.24-.01-.88-.01-1.73-2.78.62-3.37-1.37-3.37-1.37-.45-1.18-1.11-1.5-1.11-1.5-.91-.64.07-.63.07-.63 1 .07 1.53 1.05 1.53 1.05.9 1.57 2.36 1.12 2.94.86.09-.67.35-1.12.64-1.38-2.22-.26-4.56-1.14-4.56-5.06 0-1.12.39-2.03 1.03-2.75-.1-.26-.45-1.3.1-2.71 0 0 .84-.27 2.75 1.05A9.38 9.38 0 0112 6.84c.85 0 1.71.12 2.51.35 1.91-1.32 2.75-1.05 2.75-1.05.55 1.41.2 2.45.1 2.71.64.72 1.03 1.63 1.03 2.75 0 3.93-2.34 4.8-4.57 5.05.36.32.68.94.68 1.9 0 1.37-.01 2.47-.01 2.81 0 .27.18.59.69.49A10.22 10.22 0 0022 12.23C22 6.58 17.52 2 12 2z" />
              </svg>
              Continue with GitHub
            </button>
          </div>

          {/* Bottom Switch Link */}
          <div className="mt-6 text-center text-xs text-slate-500">
            {mode === 'login' ? (
              <>
                Don&apos;t have an account?{' '}
                <button
                  type="button"
                  onClick={() => switchMode('register')}
                  className="font-bold text-[#6D3AED] hover:underline inline-flex items-center gap-1"
                >
                  Register here <ArrowRight className="w-3.5 h-3.5" />
                </button>
              </>
            ) : (
              <>
                Already have an account?{' '}
                <button
                  type="button"
                  onClick={() => switchMode('login')}
                  className="font-bold text-[#6D3AED] hover:underline inline-flex items-center gap-1"
                >
                  Login here <ArrowRight className="w-3.5 h-3.5" />
                </button>
              </>
            )}
          </div>
        </div>
      </div>

      {/* Real OAuth Configuration Modal (shown when OAuth keys are not yet added to backend/.env) */}
      {oauthSetupModal && (
        <div className="fixed inset-0 z-50 bg-slate-900/50 backdrop-blur-sm flex items-center justify-center p-4">
          <div className="bg-white rounded-2xl shadow-2xl border border-slate-200 max-w-md w-full p-6 space-y-4">
            <div className="flex items-center justify-between">
              <h3 className="text-base font-bold text-slate-800">
                Enable Real {oauthSetupModal} Sign-In
              </h3>
              <button
                type="button"
                onClick={() => setOauthSetupModal(null)}
                className="p-1.5 rounded-lg hover:bg-slate-100 text-slate-500"
              >
                <X className="w-4 h-4" />
              </button>
            </div>

            <p className="text-xs text-slate-600 leading-relaxed">
              To sign in with your real {oauthSetupModal === 'Google' ? 'Google Gmail account' : 'GitHub account'}, add your OAuth App credentials in{' '}
              <code className="px-1.5 py-0.5 rounded bg-slate-100 text-slate-800 font-semibold">
                backend/.env
              </code>{' '}
              and restart the backend server:
            </p>

            <div className="bg-slate-900 text-slate-100 rounded-xl p-3.5 text-[11px] font-mono space-y-1 overflow-x-auto">
              {oauthSetupModal === 'Google' ? (
                <>
                  <div>GOOGLE_CLIENT_ID=your_google_client_id</div>
                  <div>GOOGLE_CLIENT_SECRET=your_google_client_secret</div>
                  <div>GOOGLE_REDIRECT_URI={providers.googleCallbackUrl}</div>
                </>
              ) : (
                <>
                  <div>GITHUB_CLIENT_ID=your_github_client_id</div>
                  <div>GITHUB_CLIENT_SECRET=your_github_client_secret</div>
                  <div>GITHUB_REDIRECT_URI={providers.githubCallbackUrl}</div>
                </>
              )}
            </div>

            <p className="text-[11px] text-slate-500 leading-relaxed">
              {oauthSetupModal === 'Google'
                ? 'In Google Cloud Console → APIs & Services → Credentials → Create OAuth Client ID (Web application), add the redirect URI above.'
                : 'In GitHub → Settings → Developer settings → OAuth Apps → New OAuth App, set the Authorization callback URL above.'}
            </p>

            <button
              type="button"
              onClick={() => setOauthSetupModal(null)}
              className="w-full py-2.5 rounded-xl bg-brand-purple hover:bg-brand-indigo text-white text-xs font-semibold transition"
            >
              Got it
            </button>
          </div>
        </div>
      )}
    </div>
  );
}
