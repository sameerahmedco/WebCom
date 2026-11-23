#include "profile_runtime.h"
#include "adblock_interceptor.h"
#include <QWebEngineProfile>
#include <QWebEngineSettings>
#include <QWebEngineExtensionManager>
#include <QWebEngineExtensionInfo>
#include <QDir>
ProfileRuntime::ProfileRuntime(const QString& name,const QString& dataRoot,QObject* parent):QObject(parent),name_(name){
    // An unnamed Qt WebEngine profile is off the record. Never configure disk-backed
    // storage, cookies, cache or permissions for private windows. This also prevents
    // accidentally creating a writable Profiles/ directory during private startup.
    if(name_.isEmpty()){
        profile_=new QWebEngineProfile(this);
        profile_->setHttpCacheType(QWebEngineProfile::MemoryHttpCache);
        profile_->setPersistentCookiesPolicy(QWebEngineProfile::NoPersistentCookies);
        profile_->setPersistentPermissionsPolicy(QWebEngineProfile::PersistentPermissionsPolicy::StoreInMemory);
    }else{
        profile_=new QWebEngineProfile(name_,this);
        const auto base=dataRoot+"/Profiles/"+name_.toLower();
        QDir().mkpath(base+"/storage");QDir().mkpath(base+"/cache");
        profile_->setPersistentStoragePath(base+"/storage");
        profile_->setCachePath(base+"/cache");
        profile_->setHttpCacheType(QWebEngineProfile::DiskHttpCache);
        profile_->setPersistentCookiesPolicy(QWebEngineProfile::AllowPersistentCookies);
        profile_->setPersistentPermissionsPolicy(QWebEngineProfile::PersistentPermissionsPolicy::StoreOnDisk);
    }
    profile_->setSpellCheckEnabled(true);
    auto* settings=profile_->settings();settings->setAttribute(QWebEngineSettings::LocalContentCanAccessFileUrls,false);settings->setAttribute(QWebEngineSettings::LocalContentCanAccessRemoteUrls,false);settings->setAttribute(QWebEngineSettings::HyperlinkAuditingEnabled,false);settings->setAttribute(QWebEngineSettings::FullScreenSupportEnabled,true);settings->setAttribute(QWebEngineSettings::ScreenCaptureEnabled,true);settings->setAttribute(QWebEngineSettings::PdfViewerEnabled,true);settings->setAttribute(QWebEngineSettings::ScrollAnimatorEnabled,true);
    blocker_=new AdBlockInterceptor(profile_);profile_->setUrlRequestInterceptor(blocker_);
}
void ProfileRuntime::loadBundledExtension(const QString& path){
    auto* manager=profile_->extensionManager();if(!manager)return;
    QObject::connect(manager,&QWebEngineExtensionManager::loadFinished,manager,[manager](const QWebEngineExtensionInfo& info){if(info.isLoaded())manager->setExtensionEnabled(info,true);});
    manager->loadExtension(path);
}
