import { Link, useLocation } from 'react-router-dom'
import { ArrowIcon } from './Icons.jsx'

// The close and the footer, on the warm dark ground that ends the page. Its one action takes the
// reader back to the list (and its filters) at an ordinary button size.
function SiteFooter() {
  const isHome = useLocation().pathname === '/'
  const To = isHome ? 'a' : Link
  const target = (hash) => (isHome ? { href: hash } : { to: `/${hash}` })
  const year = new Date().getFullYear()
  return (
    <footer className="closing ground-dark" data-glow="end" aria-labelledby="closing-title">
      <div className="wrap closing__wrap">
        <div className="closing__close">
          <h2 id="closing-title" className="closing__title">Programul Clujului, <span className="nowrap">într-o</span> singură listă</h2>
          <p className="closing__line">Azi, mâine sau în weekend: vezi data, locul și prețul, apoi iei biletul de pe <span className="nowrap">site-ul sursei</span>.</p>
          <To className="btn btn--primary btn--lg" {...target('#evenimente')}>
            <span>Înapoi la evenimente</span>
            <ArrowIcon direction="up" />
          </To>
        </div>
        <div className="closing__directory">
          <div className="closing__brand">
            <img src="/images/gocluj-white.svg" alt="GoCluj" width="150" height="40" />
            <p>Evenimente din Cluj-Napoca, adunate de pe iaBilet și LiveTickets.</p>
          </div>
          <nav aria-label="Linkuri în subsol" className="closing__links">
            <h3 className="closing__head">Pagina</h3>
            <To className="closing__link" {...target('#evenimente')}>Evenimente</To>
            <Link className="closing__link" to="/harta">Hartă</Link>
            <To className="closing__link" {...target('#top')}>Începutul paginii</To>
          </nav>
          <p className="closing__legal">© {year} GoCluj. Numele, pozele și prețurile evenimentelor aparțin organizatorilor și site-urilor sursă.</p>
        </div>
      </div>
    </footer>
  )
}

export default SiteFooter
