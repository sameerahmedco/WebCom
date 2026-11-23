#pragma once
#include <QWebEnginePage>
class BrowserWindow;
class BrowserPage final : public QWebEnginePage {
public:
    BrowserPage(QWebEngineProfile* profile,BrowserWindow* window,QObject* parent=nullptr);
protected:
    bool acceptNavigationRequest(const QUrl& url,NavigationType type,bool isMainFrame) override;
    QWebEnginePage* createWindow(WebWindowType type) override;
private:
    BrowserWindow* window_;
};
