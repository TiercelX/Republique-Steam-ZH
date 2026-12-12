#pragma once

namespace fsr_smoke
{
using Microsoft::WRL::ComPtr;

static void Require(HRESULT result, const char* operation)
{
    if (FAILED(result))
    {
        std::cerr << operation << " failed: 0x" << std::hex << result << '\n';
        throw std::runtime_error(operation);
    }
}

static void Transition(ID3D12GraphicsCommandList* list, ID3D12Resource* texture,
    D3D12_RESOURCE_STATES before, D3D12_RESOURCE_STATES after)
{
    D3D12_RESOURCE_BARRIER barrier = {};
    barrier.Type = D3D12_RESOURCE_BARRIER_TYPE_TRANSITION;
    barrier.Transition = { texture, D3D12_RESOURCE_BARRIER_ALL_SUBRESOURCES, before, after };
    list->ResourceBarrier(1, &barrier);
}

static ComPtr<ID3D12Resource> Texture(ID3D12Device* device, FfxApiDimensions2D size, DXGI_FORMAT format,
    D3D12_RESOURCE_FLAGS flags, D3D12_RESOURCE_STATES state)
{
    D3D12_HEAP_PROPERTIES heap = { D3D12_HEAP_TYPE_DEFAULT };
    D3D12_RESOURCE_DESC desc = {};
    desc.Dimension = D3D12_RESOURCE_DIMENSION_TEXTURE2D;
    desc.Width = size.width;
    desc.Height = size.height;
    desc.DepthOrArraySize = 1;
    desc.MipLevels = 1;
    desc.Format = format;
    desc.SampleDesc.Count = 1;
    desc.Flags = flags;
    ComPtr<ID3D12Resource> texture;
    Require(device->CreateCommittedResource(&heap, D3D12_HEAP_FLAG_NONE, &desc, state, nullptr,
        IID_PPV_ARGS(&texture)), "Create texture");
    return texture;
}

static void Dispatch(ID3D12Device* device, PfnFfxDispatch dispatch, ffxContext* context,
    FfxApiDimensions2D input, FfxApiDimensions2D outputSize)
{
    ComPtr<ID3D12CommandQueue> queue;
    const D3D12_COMMAND_QUEUE_DESC queueDesc = {};
    Require(device->CreateCommandQueue(&queueDesc, IID_PPV_ARGS(&queue)), "Create graphics queue");
    ComPtr<ID3D12CommandAllocator> allocator;
    Require(device->CreateCommandAllocator(D3D12_COMMAND_LIST_TYPE_DIRECT, IID_PPV_ARGS(&allocator)), "Create allocator");
    ComPtr<ID3D12GraphicsCommandList> list;
    Require(device->CreateCommandList(0, D3D12_COMMAND_LIST_TYPE_DIRECT, allocator.Get(), nullptr,
        IID_PPV_ARGS(&list)), "Create command list");

    const auto rt = D3D12_RESOURCE_FLAG_ALLOW_RENDER_TARGET;
    const auto rtState = D3D12_RESOURCE_STATE_RENDER_TARGET;
    auto color = Texture(device, input, DXGI_FORMAT_R16G16B16A16_FLOAT, rt, rtState);
    auto depth = Texture(device, input, DXGI_FORMAT_R32_FLOAT, rt, rtState);
    auto motion = Texture(device, input, DXGI_FORMAT_R16G16_FLOAT, rt, rtState);
    auto output = Texture(device, outputSize, DXGI_FORMAT_R16G16B16A16_FLOAT,
        D3D12_RESOURCE_FLAG_ALLOW_UNORDERED_ACCESS, D3D12_RESOURCE_STATE_UNORDERED_ACCESS);

    D3D12_DESCRIPTOR_HEAP_DESC heapDesc = {};
    heapDesc.Type = D3D12_DESCRIPTOR_HEAP_TYPE_RTV;
    heapDesc.NumDescriptors = 3;
    ComPtr<ID3D12DescriptorHeap> rtv;
    Require(device->CreateDescriptorHeap(&heapDesc, IID_PPV_ARGS(&rtv)), "Create RTV descriptors");
    auto handle = rtv->GetCPUDescriptorHandleForHeapStart();
    const UINT step = device->GetDescriptorHandleIncrementSize(heapDesc.Type);
    ID3D12Resource* textures[] = { color.Get(), depth.Get(), motion.Get() };
    const float values[][4] = { { .25f, .25f, .25f, 1.f }, { .5f, 0, 0, 0 }, { 0, 0, 0, 0 } };
    for (int i = 0; i < 3; ++i)
    {
        device->CreateRenderTargetView(textures[i], nullptr, handle);
        list->ClearRenderTargetView(handle, values[i], 0, nullptr);
        if (i == 0)
        {
            const D3D12_RECT right = { static_cast<LONG>(input.width / 2), 0,
                static_cast<LONG>(input.width), static_cast<LONG>(input.height) };
            const float bright[] = { .75f, .75f, .75f, 1.f };
            list->ClearRenderTargetView(handle, bright, 1, &right);
        }
        Transition(list.Get(), textures[i], rtState, D3D12_RESOURCE_STATE_NON_PIXEL_SHADER_RESOURCE);
        handle.ptr += step;
    }

    ffxDispatchDescUpscale desc = {};
    desc.header.type = FFX_API_DISPATCH_DESC_TYPE_UPSCALE;
    desc.commandList = list.Get();
    desc.color = ffxApiGetResourceDX12(color.Get());
    desc.depth = ffxApiGetResourceDX12(depth.Get());
    desc.motionVectors = ffxApiGetResourceDX12(motion.Get());
    desc.output = ffxApiGetResourceDX12(output.Get(), FFX_API_RESOURCE_STATE_UNORDERED_ACCESS);
    desc.motionVectorScale = { 1.f, 1.f };
    desc.renderSize = input;
    desc.upscaleSize = outputSize;
    desc.frameTimeDelta = 16.667f;
    desc.preExposure = 1.f;
    desc.reset = true;
    desc.cameraNear = .1f;
    desc.cameraFar = 1000.f;
    desc.cameraFovAngleVertical = 1.0472f;
    desc.viewSpaceToMetersFactor = 1.f;
    const auto status = dispatch(context, &desc.header);
    if (status)
    {
        std::cerr << "FSR dispatch failed: " << status << '\n';
        throw std::runtime_error("FSR dispatch");
    }

    const auto textureDesc = output->GetDesc();
    D3D12_PLACED_SUBRESOURCE_FOOTPRINT footprint = {};
    UINT64 size = 0;
    device->GetCopyableFootprints(&textureDesc, 0, 1, 0, &footprint, nullptr, nullptr, &size);
    D3D12_RESOURCE_DESC buffer = {};
    buffer.Dimension = D3D12_RESOURCE_DIMENSION_BUFFER;
    buffer.Width = size;
    buffer.Height = buffer.DepthOrArraySize = buffer.MipLevels = 1;
    buffer.SampleDesc.Count = 1;
    buffer.Layout = D3D12_TEXTURE_LAYOUT_ROW_MAJOR;
    const D3D12_HEAP_PROPERTIES readHeap = { D3D12_HEAP_TYPE_READBACK };
    ComPtr<ID3D12Resource> readback;
    Require(device->CreateCommittedResource(&readHeap, D3D12_HEAP_FLAG_NONE, &buffer,
        D3D12_RESOURCE_STATE_COPY_DEST, nullptr, IID_PPV_ARGS(&readback)), "Create readback buffer");
    Transition(list.Get(), output.Get(), D3D12_RESOURCE_STATE_UNORDERED_ACCESS, D3D12_RESOURCE_STATE_COPY_SOURCE);
    D3D12_TEXTURE_COPY_LOCATION from = { output.Get(), D3D12_TEXTURE_COPY_TYPE_SUBRESOURCE_INDEX };
    from.SubresourceIndex = 0;
    D3D12_TEXTURE_COPY_LOCATION to = { readback.Get(), D3D12_TEXTURE_COPY_TYPE_PLACED_FOOTPRINT };
    to.PlacedFootprint = footprint;
    list->CopyTextureRegion(&to, 0, 0, 0, &from, nullptr);
    Require(list->Close(), "Close command list");

    ComPtr<ID3D12Fence> fence;
    Require(device->CreateFence(0, D3D12_FENCE_FLAG_NONE, IID_PPV_ARGS(&fence)), "Create fence");
    ID3D12CommandList* commands[] = { list.Get() };
    queue->ExecuteCommandLists(1, commands);
    Require(queue->Signal(fence.Get(), 1), "Signal readback fence");
    Require(fence->SetEventOnCompletion(1, nullptr), "Wait for readback fence");
    Require(device->GetDeviceRemovedReason(), "GPU dispatch");

    void* mapping = nullptr;
    const D3D12_RANGE read = { 0, static_cast<SIZE_T>(size) };
    Require(readback->Map(0, &read, &mapping), "Map output");
    const auto row = reinterpret_cast<const uint16_t*>(static_cast<const uint8_t*>(mapping) +
        footprint.Offset + static_cast<size_t>(outputSize.height / 2) * footprint.Footprint.RowPitch);
    // Positive half-float values are ordered by their integer representation.
    const uint16_t left = row[(outputSize.width / 4) * 4];
    const uint16_t right = row[(outputSize.width * 3 / 4) * 4];
    const D3D12_RANGE noWrite = { 0, 0 };
    readback->Unmap(0, &noWrite);
    if (left < 0x3000 || left > 0x3800 || right < 0x3800 || right > 0x3c00 || right <= left)
        throw std::runtime_error("Unexpected GPU output for the two input shades");
    std::cout << "GPU output verified: " << input.width << 'x' << input.height << " -> "
        << outputSize.width << 'x' << outputSize.height << "; center samples 0x"
        << std::hex << left << ", 0x" << right << std::dec << '\n';
}
}
