#include "browser_page.h"
#include "browser_window.h"
BrowserPage::BrowserPage(QWebEngineProfile* profile,BrowserWindow* window,QObject* parent):QWebEnginePage(profile,parent),window_(window){}
bool BrowserPage::acceptNavigationRequest(const QUrl& url,NavigationType type,bool isMainFrame){if(isMainFrame&&url.scheme()=="webcom"){window_->navigateInternal(url.toString());return false;}return QWebEnginePage::acceptNavigationRequest(url,type,isMainFrame);}
QWebEnginePage* BrowserPage::createWindow(WebWindowType){auto* view=window_->createTab(QStringLiteral("about:blank"),true);return view?view->page():nullptr;}
