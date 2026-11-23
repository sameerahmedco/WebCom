#pragma once
#include <QWebEngineUrlRequestInterceptor>
#include <QSet>
#include <QString>
class AdBlockInterceptor final : public QWebEngineUrlRequestInterceptor {
public:
    explicit AdBlockInterceptor(QObject* parent=nullptr);
    void setEnabled(bool enabled){enabled_=enabled;}
    void setPausedHosts(const QSet<QString>& hosts){pausedHosts_=hosts;}
    void interceptRequest(QWebEngineUrlRequestInfo& info) override;
private:
    bool enabled_=true;QSet<QString> pausedHosts_;
};
