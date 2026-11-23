#include "browser_window.h"

#include <QApplication>
#include <QCoreApplication>
#include <QCryptographicHash>
#include <QGuiApplication>
#include <QIcon>
#include <QJsonArray>
#include <QJsonDocument>
#include <QJsonObject>
#include <QDir>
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
#include <QVariant>
#include <cstdio>
#include <memory>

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
    if(QCoreApplication::arguments().contains(QStringLiteral("--acceptance-smoke"))){
        BrowserWindow smokeWindow(true);
        smokeWindow.show();
        auto* view=smokeWindow.createTab(QStringLiteral("about:blank"),true);
        const auto finished=std::make_shared<bool>(false);
        auto finish=[&app,finished](bool passed,const QString& detail,const QString& platform){
            if(*finished)return;
            *finished=true;
            QJsonObject evidence;
            evidence.insert(QStringLiteral("schema"),QStringLiteral("webcom-linux-native-smoke-v1"));
            evidence.insert(QStringLiteral("product"),QStringLiteral("WebCom v3"));
            evidence.insert(QStringLiteral("version"),QCoreApplication::applicationVersion());
            evidence.insert(QStringLiteral("engine"),QStringLiteral("Qt WebEngine"));
            evidence.insert(QStringLiteral("platform"),platform);
            evidence.insert(QStringLiteral("private_profile"),true);
            evidence.insert(QStringLiteral("dom_javascript"),passed);
            evidence.insert(QStringLiteral("status"),passed?QStringLiteral("passed"):QStringLiteral("failed"));
            evidence.insert(QStringLiteral("detail"),detail);
            evidence.insert(QStringLiteral("pid"),static_cast<qint64>(QCoreApplication::applicationPid()));
            const auto output=QJsonDocument(evidence).toJson(QJsonDocument::Compact);
            std::fprintf(stdout,"WEBCOM_ACCEPTANCE_JSON=%s\n",output.constData());
            std::fflush(stdout);
            QTimer::singleShot(0,&app,[&app,passed]{app.exit(passed?0:3);});
        };
        QObject::connect(view,&QWebEngineView::loadFinished,&app,[view,finish](bool ok){
            if(!ok)return;
            const bool offRecord=view->page()&&view->page()->profile()&&view->page()->profile()->isOffTheRecord();
            view->page()->runJavaScript(QStringLiteral(
                "document.title === 'WebCom native smoke' && "
                "document.getElementById('webcom-smoke')?.textContent === 'ready' && "
                "(6 * 7 === 42)"),[offRecord,finish](const QVariant& value){
                    if(offRecord&&value.toBool())
                        finish(true,QStringLiteral("Private Qt WebEngine page rendered and executed JavaScript"),QGuiApplication::platformName());
                });
        });
        QTimer::singleShot(0,&app,[view]{
            view->setHtml(QStringLiteral("<!doctype html><html><head><meta charset='utf-8'><title>WebCom native smoke</title></head>"
                "<body><div id='webcom-smoke'>ready</div></body></html>"),QUrl(QStringLiteral("about:blank")));
        });
        QTimer::singleShot(20000,&app,[finish]{
            finish(false,QStringLiteral("Qt WebEngine did not complete the isolated DOM/JavaScript check within 20 seconds"),QGuiApplication::platformName());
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
