#include "browser_window.h"
#include "onboarding_model.h"

#include <QApplication>
#include <QCoreApplication>
#include <QCryptographicHash>
#include <QGuiApplication>
#include <QIcon>
#include <QJsonArray>
#include <QJsonDocument>
#include <QJsonObject>
#include <QDir>
#include <QFileInfo>
#include <QFileDevice>
#include <QLockFile>
#include <QMessageBox>
#include <QLocalServer>
#include <QLocalSocket>
#include <QStandardPaths>
#include <QStringList>
#include <QUrl>
#include <QWebEngineView>
#include <QWebEnginePage>
#include <QWebEngineProfile>
#include <QTimer>
#include <QPointer>
#include <QVariant>
#include <cstdio>
#include <memory>
#include <initializer_list>
#include <utility>

namespace {
constexpr int kMaxForwardedUrls=16;
constexpr qsizetype kMaxLaunchMessageBytes=64*1024;
QStringList StartupUrls(const QStringList& arguments,bool& privateMode){
    QStringList urls;
    for(int i=1;i<arguments.size();++i){
        const auto arg=arguments[i].trimmed();
        if(arg==QStringLiteral("--private")||arg==QStringLiteral("--incognito")){privateMode=true;continue;}
        if(arg.startsWith(QLatin1Char('-')))continue;
        const QUrl url(arg);
        if(url.isValid()&&(url.scheme()==QStringLiteral("http")||url.scheme()==QStringLiteral("https"))&&urls.size()<kMaxForwardedUrls&&arg.size()<=8192)urls.push_back(url.toString());
    }
    return urls;
}
// The QA command-line switches must never write into a user's actual
// browser profile, even if the opt-in environment flag was set accidentally.
// The Python runner creates one fresh private directory directly below the
// system temp directory and explicitly assigns all XDG data paths within it.
bool HasIsolatedAcceptanceStorage(){
    if(qEnvironmentVariable("WEBCOM_ACCEPTANCE_ISOLATED")!=QStringLiteral("1"))return false;
    const QFileInfo rootInfo(qEnvironmentVariable("WEBCOM_ACCEPTANCE_ROOT"));
    if(!rootInfo.isAbsolute()||!rootInfo.isDir()||rootInfo.isSymLink())return false;
    const QString root=rootInfo.canonicalFilePath();
    const QString temp=QFileInfo(QDir::tempPath()).canonicalFilePath();
    if(root.isEmpty()||temp.isEmpty()||QFileInfo(root).absolutePath()!=temp||
        !QFileInfo(root).fileName().startsWith(QStringLiteral("webcom-native-smoke-")))return false;
    const auto permissions=rootInfo.permissions();
    if(permissions.testFlag(QFileDevice::ReadGroup)||permissions.testFlag(QFileDevice::WriteGroup)||
       permissions.testFlag(QFileDevice::ExeGroup)||permissions.testFlag(QFileDevice::ReadOther)||
       permissions.testFlag(QFileDevice::WriteOther)||permissions.testFlag(QFileDevice::ExeOther))return false;
    for(const auto& item: std::initializer_list<std::pair<const char*,const char*>>{
        {"HOME","home"},{"XDG_CONFIG_HOME","config"},
        {"XDG_CACHE_HOME","cache"},{"XDG_DATA_HOME","data"}}){
        const QFileInfo child(qEnvironmentVariable(item.first));
        if(!child.isAbsolute()||!child.isDir()||child.isSymLink()||
           child.canonicalFilePath()!=root+QLatin1Char('/')+QString::fromLatin1(item.second))return false;
    }
    // QStandardPaths resolves the application's real normal-profile location.
    // Its output must be nested under the fresh QA XDG data root.
    const QString data=QDir::cleanPath(QStandardPaths::writableLocation(QStandardPaths::AppLocalDataLocation));
    return data.startsWith(root+QStringLiteral("/data/"));
}
QString InstanceName(){
    const auto root=QStandardPaths::writableLocation(QStandardPaths::AppLocalDataLocation).toUtf8();
    const auto digest=QCryptographicHash::hash(root,QCryptographicHash::Sha256).toHex().left(20);
    return QStringLiteral("webcom-v3-")+QString::fromLatin1(digest);
}
bool ForwardToExisting(const QString& serverName,const QStringList& urls){
    QLocalSocket socket;
    socket.connectToServer(serverName,QIODevice::WriteOnly);
    if(!socket.waitForConnected(500))return false;
    QJsonArray array;for(const auto& url:urls)array.append(url);
    QJsonObject message;message.insert(QStringLiteral("urls"),array);
    const auto payload=QJsonDocument(message).toJson(QJsonDocument::Compact)+QByteArray("\n");
    if(payload.size()>kMaxLaunchMessageBytes)return false;
    if(socket.write(payload)!=payload.size())return false;
    if(!socket.waitForBytesWritten(1000))return false;
    socket.disconnectFromServer();
    return true;
}
}

int main(int argc,char** argv){
    QCoreApplication::setOrganizationName("WebCom");
    QCoreApplication::setApplicationName("WebCom");
    QCoreApplication::setApplicationVersion("3.0.0");
    QApplication app(argc,argv);
    QGuiApplication::setApplicationDisplayName(QStringLiteral("WebCom"));
    QGuiApplication::setDesktopFileName(QStringLiteral("webcom"));
    app.setStyle("Fusion");
    const auto themed=QIcon::fromTheme(QStringLiteral("webcom"));
    if(!themed.isNull())app.setWindowIcon(themed);

    // Acceptance mode is opt-in and never opens an existing normal profile.
    // It exercises the real BrowserWindow + Qt WebEngine render/JS lifecycle,
    // rather than considering a mere application startup to be a passing test.
    const bool normalAcceptance=QCoreApplication::arguments().contains(QStringLiteral("--acceptance-normal-smoke"));
    if(QCoreApplication::arguments().contains(QStringLiteral("--acceptance-smoke")) || normalAcceptance){
        if(!HasIsolatedAcceptanceStorage()){
            std::fprintf(stderr,"Native acceptance requires a private, temporary QA root and isolated XDG storage.\n");
            return 7;
        }
        // Acceptance never reads a real profile: the Python harness gives it
        // isolated HOME/XDG directories. Normal-mode QA bypasses only the
        // first-run welcome tab so it can measure exactly one real tab.
        if(normalAcceptance){
            // This flag would otherwise touch the caller's normal profile.
            // It is permitted only inside the explicitly isolated QA harness.
            if(qEnvironmentVariable("WEBCOM_ACCEPTANCE_ISOLATED")!=QStringLiteral("1")){
                std::fprintf(stderr,"Normal acceptance requires isolated QA XDG storage.\n");
                return 6;
            }
            const auto isolatedData=QStandardPaths::writableLocation(QStandardPaths::AppLocalDataLocation);
            std::string error;
            if(isolatedData.isEmpty() || !webcom::SaveOnboardingState(
                std::filesystem::path(isolatedData.toStdString()),{true},&error)){
                std::fprintf(stderr,"Cannot create isolated normal-profile acceptance state: %s\n",error.c_str());
                return 5;
            }
        }
        BrowserWindow smokeWindow(!normalAcceptance);
        smokeWindow.show();
        // Private BrowserWindow already creates exactly one initial tab.
        // Reuse it instead of accidentally measuring two WebEngine tabs.
        const auto views=smokeWindow.findChildren<QWebEngineView*>();
        if(views.size()!=1){
            std::fprintf(stderr,"WebCom native acceptance requires exactly one browser tab; found %lld\n",static_cast<long long>(views.size()));
            return 4;
        }
        auto* view=views.front();
        const auto finished=std::make_shared<bool>(false);
        auto finish=[&app,finished,normalAcceptance](bool passed,const QString& detail,const QString& platform){
            if(*finished)return;
            *finished=true;
            QJsonObject evidence;
            evidence.insert(QStringLiteral("schema"),QStringLiteral("webcom-linux-native-smoke-v1"));
            evidence.insert(QStringLiteral("product"),QStringLiteral("WebCom v3"));
            evidence.insert(QStringLiteral("version"),QCoreApplication::applicationVersion());
            evidence.insert(QStringLiteral("engine"),QStringLiteral("Qt WebEngine"));
            evidence.insert(QStringLiteral("platform"),platform);
            evidence.insert(QStringLiteral("private_profile"),!normalAcceptance);
            evidence.insert(QStringLiteral("profile_mode"),normalAcceptance?QStringLiteral("normal"):QStringLiteral("private"));
            evidence.insert(QStringLiteral("tab_count"),1);
            evidence.insert(QStringLiteral("dom_javascript"),passed);
            evidence.insert(QStringLiteral("status"),passed?QStringLiteral("passed"):QStringLiteral("failed"));
            evidence.insert(QStringLiteral("detail"),detail);
            evidence.insert(QStringLiteral("pid"),static_cast<qint64>(QCoreApplication::applicationPid()));
            const auto output=QJsonDocument(evidence).toJson(QJsonDocument::Compact);
            std::fprintf(stdout,"WEBCOM_ACCEPTANCE_JSON=%s\n",output.constData());
            std::fflush(stdout);
            QTimer::singleShot(0,&app,[&app,passed]{app.exit(passed?0:3);});
        };
        // Keep the real renderer alive after DOM execution. The native memory
        // runner samples the browser + WebEngine process tree over this window;
        // a sub-second success marker cannot establish a steady-state budget.
        constexpr int kNativeMemoryObservationMs=4500;
        QObject::connect(view,&QWebEngineView::loadFinished,&app,[view,finish,normalAcceptance,&app,kNativeMemoryObservationMs](bool ok){
            if(!ok)return;
            const bool offRecord=view->page()&&view->page()->profile()&&view->page()->profile()->isOffTheRecord();
            const QPointer<QWebEngineView> guardedView(view);
            view->page()->runJavaScript(QStringLiteral(
                "document.title === 'WebCom native smoke' && "
                "document.getElementById('webcom-smoke')?.textContent === 'ready' && "
                "document.querySelectorAll('.smoke-row').length === 48 && "
                "(6 * 7 === 42)"),[offRecord,guardedView,finish,normalAcceptance,&app,kNativeMemoryObservationMs](const QVariant& value){
                    if(guardedView.isNull()){
                        finish(false,QStringLiteral("WebEngine view was removed before DOM verification"),QGuiApplication::platformName());
                        return;
                    }
                    if(offRecord==!normalAcceptance&&value.toBool()){
                        const auto platform=QGuiApplication::platformName();
                        // The renderer must still be alive and executing JS
                        // after the observation interval. A timer alone is
                        // not evidence of a stable WebEngine process.
                        const QPointer<QWebEngineView> steadyView(guardedView);
                        QTimer::singleShot(kNativeMemoryObservationMs,&app,[steadyView,finish,normalAcceptance,platform]{
                            if(steadyView.isNull() || !steadyView->page()){
                                finish(false,QStringLiteral("WebEngine view was destroyed during sustained observation"),platform);
                                return;
                            }
                            steadyView->page()->runJavaScript(QStringLiteral(
                                "document.title === 'WebCom native smoke' && "
                                "document.getElementById('webcom-smoke')?.textContent === 'ready' && "
                                "document.querySelectorAll('.smoke-row').length === 48"),
                                [finish,normalAcceptance,platform](const QVariant& confirmed){
                                    const bool stillRendering=confirmed.toBool();
                                    finish(stillRendering,stillRendering?
                                        (normalAcceptance?
                                            QStringLiteral("Normal WebEngine DOM reverified after sustained memory sampling"):
                                            QStringLiteral("Private WebEngine DOM reverified after sustained memory sampling")):
                                        QStringLiteral("WebEngine DOM no longer rendered after observation window"),
                                        platform);
                                });
                        });
                    }
                });
        });
        QTimer::singleShot(0,&app,[view]{
            view->setHtml(QStringLiteral("<!doctype html><html><head><meta charset='utf-8'><title>WebCom native smoke</title></head>"
                "<body><div id='webcom-smoke'>ready</div><main id='content'></main>"
                "<script>for(let i=0;i<48;i++){const row=document.createElement('section');"
                "row.className='smoke-row';row.textContent='Browser UI smoke row '+i;"
                "document.getElementById('content').appendChild(row)}</script></body></html>"),
                QUrl(QStringLiteral("about:blank")));
        });
        QTimer::singleShot(30000,&app,[finish]{
            finish(false,QStringLiteral("Qt WebEngine did not complete the isolated DOM/JavaScript and sustained memory observation within 30 seconds"),QGuiApplication::platformName());
        });
        return app.exec();
    }

    bool privateMode=false;
    const auto startupUrls=StartupUrls(QCoreApplication::arguments(),privateMode);
    if(privateMode){
        BrowserWindow privateWindow(true);
        privateWindow.show();
        privateWindow.openExternalUrls(startupUrls);
        return app.exec();
    }

    const auto serverName=InstanceName();
    const auto dataRoot=QStandardPaths::writableLocation(QStandardPaths::AppLocalDataLocation);
    QDir().mkpath(dataRoot);
    QLockFile instanceLock(dataRoot+QStringLiteral("/normal-instance.lock"));
    instanceLock.setStaleLockTime(10000);
    if(!instanceLock.tryLock(0)){
        if(ForwardToExisting(serverName,startupUrls))return 0;
        QMessageBox::critical(nullptr,"WebCom","Another normal WebCom process owns this profile data, but URL forwarding could not reach it. WebCom will not start a second profile writer. Close the other process or wait for its stale lock to clear, then try again.");
        return 2;
    }
    QLocalServer::removeServer(serverName);
    QLocalServer server;
    server.setSocketOptions(QLocalServer::UserAccessOption);
    if(!server.listen(serverName)){
        QMessageBox::critical(nullptr,"WebCom","WebCom could not create its user-scoped local launch channel. A second normal profile writer will not be started.");
        return 2;
    }

    BrowserWindow window(false);
    window.show();
    window.openExternalUrls(startupUrls);

    if(server.isListening()){
        QObject::connect(&server,&QLocalServer::newConnection,&app,[&server,&window]{
            while(auto* socket=server.nextPendingConnection()){
                QObject::connect(socket,&QLocalSocket::readyRead,socket,[socket,&window]{
                    auto buffer=socket->property("webcom-buffer").toByteArray();
                    // A same-user IPC peer is not trusted to send unlimited input.
                    // Bound the buffered JSON before reading to prevent memory abuse.
                    if(socket->bytesAvailable()>kMaxLaunchMessageBytes-buffer.size()){
                        socket->disconnectFromServer();return;
                    }
                    buffer+=socket->readAll();
                    for(;;){
                        const auto newline=buffer.indexOf('\n');
                        if(newline<0)break;
                        const auto line=buffer.left(newline);buffer.remove(0,newline+1);
                        QJsonParseError error{};const auto document=QJsonDocument::fromJson(line,&error);
                        if(error.error!=QJsonParseError::NoError||!document.isObject())continue;
                        QStringList urls;for(const auto& value:document.object().value(QStringLiteral("urls")).toArray()){
                            if(urls.size()>=kMaxForwardedUrls)break;
                            const QString raw=value.toString();
                            if(raw.size()>8192)continue;
                            const QUrl url(raw);
                            if(url.isValid()&&(url.scheme()==QStringLiteral("http")||url.scheme()==QStringLiteral("https")))urls.push_back(url.toString());
                        }
                        window.openExternalUrls(urls);
                    }
                    socket->setProperty("webcom-buffer",buffer);
                });
                QObject::connect(socket,&QLocalSocket::disconnected,socket,&QObject::deleteLater);
            }
        });
    }
    return app.exec();
}
