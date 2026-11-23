#pragma once
#include <QObject>
#include <QHash>
#include <QString>
#include <memory>
class QWebEngineProfile;class AdBlockInterceptor;
class ProfileRuntime final : public QObject {
public:
    ProfileRuntime(const QString& name,const QString& dataRoot,QObject* parent=nullptr);
    QWebEngineProfile* profile() const{return profile_;}
    QString name() const{return name_;}
    AdBlockInterceptor* blocker() const{return blocker_;}
    void loadBundledExtension(const QString& path);
private:
    QString name_;QWebEngineProfile* profile_=nullptr;AdBlockInterceptor* blocker_=nullptr;
};
