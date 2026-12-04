#include "update_signature.h"

#include <openssl/evp.h>
#include <array>
#include <memory>
#include <string_view>

namespace webcom::linux_update_security {
namespace {
int digit(char c) noexcept {
    if(c >= '0' && c <= '9') return c - '0';
    if(c >= 'a' && c <= 'f') return c - 'a' + 10;
    if(c >= 'A' && c <= 'F') return c - 'A' + 10;
    return -1;
}

template<std::size_t N>
bool decodeHex(std::string_view hex, std::array<unsigned char, N>& bytes) noexcept {
    if(hex.size() != 2 * N) return false;
    for(std::size_t i = 0; i < N; ++i) {
        const int hi = digit(hex[2 * i]);
        const int lo = digit(hex[2 * i + 1]);
        if(hi < 0 || lo < 0) return false;
        bytes[i] = static_cast<unsigned char>((hi << 4) | lo);
    }
    return true;
}
}

bool IsValidPublicKey(std::string_view public_key_hex) noexcept {
    std::array<unsigned char, 32> public_key{};
    return decodeHex(public_key_hex, public_key);
}

bool VerifyManifestSignature(std::string_view manifest_bytes,
                             std::string_view signature_hex,
                             std::string_view public_key_hex) noexcept {
    std::array<unsigned char, 32> public_key{};
    std::array<unsigned char, 64> signature{};
    if(manifest_bytes.empty() || manifest_bytes.size() > 128 * 1024 ||
       !decodeHex(public_key_hex, public_key) ||
       !decodeHex(signature_hex, signature)) return false;

    using Key = std::unique_ptr<EVP_PKEY, decltype(&EVP_PKEY_free)>;
    using Context = std::unique_ptr<EVP_MD_CTX, decltype(&EVP_MD_CTX_free)>;
    Key key(EVP_PKEY_new_raw_public_key(EVP_PKEY_ED25519, nullptr,
                                         public_key.data(), public_key.size()), EVP_PKEY_free);
    if(!key) return false;
    Context context(EVP_MD_CTX_new(), EVP_MD_CTX_free);
    if(!context || EVP_DigestVerifyInit(context.get(), nullptr, nullptr, nullptr, key.get()) != 1)
        return false;
    return EVP_DigestVerify(context.get(), signature.data(), signature.size(),
                            reinterpret_cast<const unsigned char*>(manifest_bytes.data()),
                            manifest_bytes.size()) == 1;
}
} // namespace webcom::linux_update_security
