// MIT License
//
// Copyright (c) 2022 titic
//
// Permission is hereby granted, free of charge, to any person obtaining a copy
// of this software and associated documentation files (the "Software"), to deal
// in the Software without restriction, including without limitation the rights
// to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
// copies of the Software, and to permit persons to whom the Software is
// furnished to do so, subject to the following conditions:
//
// The above copyright notice and this permission notice shall be included in
// all copies or substantial portions of the Software.
//
// Author(s): titic

#include <SdkExport.h>
#include <iostream>
#include <thread>
#include <atomic>


class FrameCallbackPrint final : public titic::IFrameCallbackInterface {

public:
    /// \copydoc titic::IFrameCallbackInterface::frame_trigger  
    virtual void frame_trigger(titic::SFrameProfilePtr frame_ptr) override;

    /// \copydoc titic::IFrameCallbackInterface::frame_trigger  
    virtual void frame_trigger(titic::SFramePointCloudPtr frame_ptr) override;

    /// \copydoc  titic::IFrameCallbackInterface::frame_trigger   
    virtual void frame_trigger(titic::SFrameImagePtr frame_ptr) override;

	/// \copydoc  titic::IFrameCallbackInterface::frame_trigger   
	virtual void frame_trigger(titic::SToolsBlockDataListPtr frame_ptr) override;
private:
    std::atomic<uint64_t> rec_count_{ 0 };
};


int main(int argc, char* argv[]) {
    using namespace titic;
    SdkDataClient::DataClientOptions opts;
    opts.server_address_ = "127.0.0.1";
    opts.server_port_ = 10062;
	opts.point_cloud_opt_ = SdkDataClient::DataClientOptions::EPointCloudConfigOpt::GEN_MESH_VERTEX_SET_INFO;	
    opts.frame_cb_ = std::make_shared<FrameCallbackPrint>();
    if (argc >= 2) {        
        opts.server_address_ = argv[1];          
    }
    if (argc == 3) {
        opts.server_port_ = static_cast<unsigned short>(std::atoi(argv[2]));
    }

    std::cout << "server ip address:\t" << opts.server_address_ << ":\t port:\t" << opts.server_port_ << std::endl;
    SdkDataClient client(opts);
    client.init_client();
    client.run_client();
    while (true){
        std::this_thread::sleep_for(std::chrono::seconds(10000));
    }
    client.unit_client();
    return 0;
}



void FrameCallbackPrint::frame_trigger(titic::SFrameProfilePtr frame_ptr) {
	
    std::cout <<"Profile:\t" << rec_count_++ << "\t" << frame_ptr->frame_id_ << std::endl;
}

void FrameCallbackPrint::frame_trigger(titic::SFramePointCloudPtr frame_ptr) {
	
	// 顶点信息
	const size_t validPointSize =  frame_ptr->mesh_vertex_with_rc_real_.size();
    std::cout <<"PointCloud:\t" << rec_count_++ << "\t" << validPointSize << std::endl;
}


void FrameCallbackPrint::frame_trigger(titic::SFrameImagePtr frame_ptr) {
    std::cout << "Image:\t" << rec_count_++ << "\t" << frame_ptr->image_width_ << std::endl;
}


void FrameCallbackPrint::frame_trigger(titic::SToolsBlockDataListPtr frame_ptr) {
	std::cout << "BlockData frame index:\t" << frame_ptr->frame_id_ << std::endl;
}



