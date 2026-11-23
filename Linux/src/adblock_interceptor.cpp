#include "adblock_interceptor.h"
#include <QWebEngineUrlRequestInfo>
#include <QUrl>
AdBlockInterceptor::AdBlockInterceptor(QObject* parent):QWebEngineUrlRequestInterceptor(parent){}
void AdBlockInterceptor::interceptRequest(QWebEngineUrlRequestInfo& info){
    if(!enabled_)return;const auto first=info.firstPartyUrl().host().toLower();if(pausedHosts_.contains(first)||pausedHosts_.contains(first.mid(first.startsWith("www.")?4:0)))return;
    const auto host=info.requestUrl().host().toLower();
    static const QStringList blocked={"doubleclick.net","googlesyndication.com","googleadservices.com","adnxs.com","adsrvr.org","criteo.com","taboola.com","outbrain.com","amazon-adsystem.com","scorecardresearch.com"};
    for(const auto& suffix:blocked)if(host==suffix||host.endsWith('.'+suffix)){info.block(true);return;}
}
