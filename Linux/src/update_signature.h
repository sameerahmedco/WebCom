#pragma once

#include <string_view>

namespace webcom::linux_update_security {
// The public key is an Ed25519 raw public key, expressed as 64 hexadecimal characters.
// The detached signature is 64 raw bytes expressed as 128 hexadecimal characters.
// All signatures cover the exact manifest bytes, including its final newline.
// A missing, malformed or mismatched key/signature always fails closed.
bool IsValidPublicKey(std::string_view public_key_hex) noexcept;
bool VerifyManifestSignature(std::string_view manifest_bytes,
                             std::string_view signature_hex,
                             std::string_view public_key_hex) noexcept;
} // namespace webcom::linux_update_security
