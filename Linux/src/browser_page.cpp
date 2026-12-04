#include "browser_page.h"
#include "browser_window.h"
#include "internal_navigation_policy.h"
#include <QUrl>
#include <QWebEngineView>

BrowserPage::BrowserPage(QWebEngineProfile* profile,BrowserWindow* window,QObject* parent)
    :QWebEnginePage(profile,parent),window_(window){
    connect(this,&QWebEnginePage::loadFinished,this,[this](bool ok){
        if(internalLoadPending_){
            trustedInternalDocument_=ok;
            internalLoadPending_=false;
        }
    });
}

void BrowserPage::loadTrustedInternalHtml(const QString& html){
    trustedInternalDocument_=false;
    internalLoadPending_=true;
    // An about:blank base keeps WebCom chrome pages away from a network origin.
    setHtml(html,QUrl(QStringLiteral("about:blank")));
}

bool BrowserPage::acceptNavigationRequest(const QUrl& url,NavigationType type,bool isMainFrame){
    if(url.scheme()==QStringLiteral("webcom")){
        // A remote page cannot navigate to webcom:action (history clear,
        // extension installation, profile operations, etc). Only a real user
        // click in an already-loaded host-created document may do that.
        if(isMainFrame && webcom::linuxhost::MayFollowRendererInternalLink(
                trustedInternalDocument_ && !internalLoadPending_,
                type==QWebEnginePage::NavigationTypeLinkClicked,isMainFrame))
            window_->navigateInternal(url.toString());
        return false;
    }
    if(isMainFrame){
        // setHtml() itself navigates to an about:/data: document. Otherwise
        // any navigation to another document immediately revokes chrome trust.
        const bool loadingOwnedHtml=internalLoadPending_ &&
            (url.toString()==QStringLiteral("about:blank") || url.scheme()==QStringLiteral("data"));
        if(!loadingOwnedHtml){
            trustedInternalDocument_=false;
            internalLoadPending_=false;
        }
    }
    return QWebEnginePage::acceptNavigationRequest(url,type,isMainFrame);
}

QWebEnginePage* BrowserPage::createWindow(WebWindowType){
    // New popups always start untrusted and cannot inherit internal chrome authority.
    auto* view=window_->createTab(QStringLiteral("about:blank"),true);
    return view?view->page():nullptr;
}
