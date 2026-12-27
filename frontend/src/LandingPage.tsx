import SchoolSuppliesIllustration from './SchoolSuppliesIllustration';
import BrandMark from './BrandMark';
import './landing.css';

export default function LandingPage({navigate}:{navigate:(path:string)=>void}){
 function go(e:React.MouseEvent<HTMLAnchorElement>,path:string){
  if(e.button!==0||e.metaKey||e.ctrlKey||e.shiftKey||e.altKey)return;
  e.preventDefault();navigate(path);
 }
 return <main className="public-landing">
  <header className="landing-header">
   <a className="landing-brand" href="/" onClick={e=>go(e,'/')}><span className="brand-mark"><BrandMark/></span><span>School Inventory</span></a>
   <nav aria-label="Account access">
    <a className="secondary" href="/login" onClick={e=>go(e,'/login')}>Sign in</a>
    <a className="primary" href="/signup" onClick={e=>go(e,'/signup')}>Sign up</a>
   </nav>
  </header>
  <section className="landing-hero" aria-labelledby="landing-title">
   <div className="landing-copy">
    <p className="landing-eyebrow"><span/> SCHOOL OPERATIONS, IN ONE PLACE</p>
    <h1 id="landing-title">Make every resource go further.</h1>
    <p className="landing-description">A clearer view of inventory, requests, procurement, and resource planning for your school.</p>
    <a className="primary landing-start" href="/login" onClick={e=>go(e,'/login')}>Explore Your Workspace <span aria-hidden="true">→</span></a>
    <div className="landing-indicators" aria-label="Platform areas">
     <span>Inventory</span><span>Procurement</span><span>Forecasting</span>
    </div>
   </div>
   <div className="landing-art" aria-hidden="true">
    <div className="landing-illustration"><SchoolSuppliesIllustration/></div>
   </div>
  </section>
 </main>;
}
