#pragma once
#include <QWebEnginePage>
#include <QString>
class BrowserWindow;
class BrowserPage final : public QWebEnginePage {
public:
    BrowserPage(QWebEngineProfile* profile,BrowserWindow* window,QObject* parent=nullptr);
    // Host-owned internal HTML is trusted only after Qt reports a successful load.
    void loadTrustedInternalHtml(const QString& html);
protected:
    bool acceptNavigationRequest(const QUrl& url,NavigationType type,bool isMainFrame) override;
    QWebEnginePage* createWindow(WebWindowType type) override;
private:
    BrowserWindow* window_;
    bool internalLoadPending_=false;
    bool trustedInternalDocument_=false;
};
