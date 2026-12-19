import type { Metadata } from 'next';
import './globals.css';
import './projects/projects.css';
import './projects/projects-overrides.css';
import './energy/energy.css';
import './economics/economics.css';
import './debt/debt.css';
import './risk/risk.css';
import './diligence/diligence.css';
import './model-evidence/model-evidence.css';
import './excel-model/excel-model.css';
import './audit-fixes.css';
import './recruiter.css';

export const metadata: Metadata = {
  title: 'VietGreen · C&I Solar Project Finance',
  description:
    'Public-data reconstruction for controlled C&I solar project finance diligence.',
};

export default function RootLayout({
  children,
}: Readonly<{
  children: React.ReactNode;
}>) {
  return (
    <html lang="en">
      <body>
        {children}
        <style>{`
[data-author-profile]{box-sizing:border-box;clear:both;position:relative;display:flex;align-items:center;justify-content:center;flex-wrap:wrap;width:100%;max-width:100vw;margin:0 auto;padding:22px 16px;gap:8px 22px;border-top:1px solid #cbd9dd;color:#17374b;background:#f5f8fa;font:500 14px/1.6 'Segoe UI',Arial,sans-serif;letter-spacing:normal;text-transform:none;text-align:center}
[data-author-profile] strong{font:700 16px/1.5 'Segoe UI',Arial,sans-serif;color:#17374b}
[data-author-profile] a{display:inline-block;font:600 14px/1.6 'Segoe UI',Arial,sans-serif;color:#12635f;text-decoration:underline;text-underline-offset:4px;text-decoration-color:#8aafab;overflow-wrap:anywhere}
[data-author-profile] a:hover,[data-author-profile] a:focus-visible{color:#773918;text-decoration-color:currentColor}
@media(max-width:620px){[data-author-profile] strong,[data-author-profile] a:first-of-type{flex-basis:100%}}
@media print{[data-author-profile]{display:none}}
`}</style>
        <div data-author-profile="" data-i18n-ignore="" role="contentinfo" aria-label="Nguyễn Phạm Khôi Nguyên">
<strong>Nguyễn Phạm Khôi Nguyên</strong>
<a href="mailto:nguyen28052005@gmail.com" rel="noopener noreferrer">nguyen28052005@gmail.com</a>
<a href="https://www.linkedin.com/in/nguy%E1%BB%85n-ph%E1%BA%A1m-kh%C3%B4i-nguy%C3%AAn-67964b404/" rel="noopener noreferrer" target="_blank">LinkedIn</a>
<a href="https://github.com/susayold" rel="noopener noreferrer" target="_blank">GitHub</a>
<a href="https://susayold.github.io/financial-risk-analytics-portfolio/" rel="noopener noreferrer" target="_blank">Portfolio</a>
</div>
      </body>
    </html>
  );
}
