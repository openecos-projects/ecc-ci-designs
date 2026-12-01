// Integration copy: expand bus pin connections to match the generated harden LEF/Liberty.
// Source ../rtl/top.v is unchanged; data_in[i]/data_out[i] map one-to-one to scalar macro pins.
// MPC top: three independent RTL cores become hard macros after core implementation.
// Exactly 20 ICS55-v2 signal IO cells: 10 PDISDU inputs and 10 PDBSDU outputs.
// Power and POC connections belong to the physical flow and are absent from RTL.
`timescale 1ns/1ps
`default_nettype none

module top (
    input wire clock,
    input wire reset,
    input wire [7:0] test_in,
    output wire [9:0] test_out
);
    wire core_clock;
    wire core_reset;
    wire [7:0] core_test_in;
    reg [9:0] core_test_out;
    wire [9:0] pad_test_out;
    wire [31:0] case1_data;
    wire [31:0] case2_data;
    wire [31:0] case3_data;
    wire [3:0] case1_observe;
    wire [2:0] case2_observe;
    wire [2:0] case3_observe;
    assign test_out = pad_test_out;

    (* keep = 1, dont_touch = "yes" *)
    PDISDU u_iocell_clock (
        .PAD(clock), .C(core_clock),
        .IE(1'b1), .ST(1'b0), .PU(1'b0), .PD(1'b0)
    );
    (* keep = 1, dont_touch = "yes" *)
    PDISDU u_iocell_reset (
        .PAD(reset), .C(core_reset),
        .IE(1'b1), .ST(1'b0), .PU(1'b0), .PD(1'b0)
    );
    genvar bit_index;
    generate
        for (bit_index = 0; bit_index < 8; bit_index = bit_index + 1) begin : g_iocell_test_in
            (* keep = 1, dont_touch = "yes" *)
            PDISDU u_iocell (
                .PAD(test_in[bit_index]), .C(core_test_in[bit_index]),
                .IE(1'b1), .ST(1'b0), .PU(1'b0), .PD(1'b0)
            );
        end
        for (bit_index = 0; bit_index < 10; bit_index = bit_index + 1) begin : g_iocell_test_out
            (* keep = 1, dont_touch = "yes" *)
            PDBSDU u_iocell (
                .PAD(pad_test_out[bit_index]), .A(core_test_out[bit_index]), .C(),
                .OE(1'b1), .IE(1'b0), .ST(1'b0),
                .PU(1'b0), .PD(1'b0), .S0(1'b0), .S1(1'b0), .S2(1'b0)
            );
        end
    endgenerate

    // Three independent cores share only clock, reset and external stimulus.
    (* keep_hierarchy = "yes", dont_touch = "yes", keep = "yes" *)
    case1_counter u_case1 (
        .clock(core_clock), .reset(core_reset),
        .data_in_0(core_test_in[0]),
        .data_in_1(core_test_in[1]),
        .data_in_2(core_test_in[2]),
        .data_in_3(core_test_in[3]),
        .data_in_4(core_test_in[4]),
        .data_in_5(core_test_in[5]),
        .data_in_6(core_test_in[6]),
        .data_in_7(core_test_in[7]),
        .data_out_0(case1_data[0]),
        .data_out_1(case1_data[1]),
        .data_out_2(case1_data[2]),
        .data_out_3(case1_data[3]),
        .data_out_4(case1_data[4]),
        .data_out_5(case1_data[5]),
        .data_out_6(case1_data[6]),
        .data_out_7(case1_data[7]),
        .data_out_8(case1_data[8]),
        .data_out_9(case1_data[9]),
        .data_out_10(case1_data[10]),
        .data_out_11(case1_data[11]),
        .data_out_12(case1_data[12]),
        .data_out_13(case1_data[13]),
        .data_out_14(case1_data[14]),
        .data_out_15(case1_data[15]),
        .data_out_16(case1_data[16]),
        .data_out_17(case1_data[17]),
        .data_out_18(case1_data[18]),
        .data_out_19(case1_data[19]),
        .data_out_20(case1_data[20]),
        .data_out_21(case1_data[21]),
        .data_out_22(case1_data[22]),
        .data_out_23(case1_data[23]),
        .data_out_24(case1_data[24]),
        .data_out_25(case1_data[25]),
        .data_out_26(case1_data[26]),
        .data_out_27(case1_data[27]),
        .data_out_28(case1_data[28]),
        .data_out_29(case1_data[29]),
        .data_out_30(case1_data[30]),
        .data_out_31(case1_data[31])
    );

    (* keep_hierarchy = "yes", dont_touch = "yes", keep = "yes" *)
    case2_alu u_case2 (
        .clock(core_clock), .reset(core_reset),
        .data_in_0(core_test_in[0]),
        .data_in_1(core_test_in[1]),
        .data_in_2(core_test_in[2]),
        .data_in_3(core_test_in[3]),
        .data_in_4(core_test_in[4]),
        .data_in_5(core_test_in[5]),
        .data_in_6(core_test_in[6]),
        .data_in_7(core_test_in[7]),
        .data_out_0(case2_data[0]),
        .data_out_1(case2_data[1]),
        .data_out_2(case2_data[2]),
        .data_out_3(case2_data[3]),
        .data_out_4(case2_data[4]),
        .data_out_5(case2_data[5]),
        .data_out_6(case2_data[6]),
        .data_out_7(case2_data[7]),
        .data_out_8(case2_data[8]),
        .data_out_9(case2_data[9]),
        .data_out_10(case2_data[10]),
        .data_out_11(case2_data[11]),
        .data_out_12(case2_data[12]),
        .data_out_13(case2_data[13]),
        .data_out_14(case2_data[14]),
        .data_out_15(case2_data[15]),
        .data_out_16(case2_data[16]),
        .data_out_17(case2_data[17]),
        .data_out_18(case2_data[18]),
        .data_out_19(case2_data[19]),
        .data_out_20(case2_data[20]),
        .data_out_21(case2_data[21]),
        .data_out_22(case2_data[22]),
        .data_out_23(case2_data[23]),
        .data_out_24(case2_data[24]),
        .data_out_25(case2_data[25]),
        .data_out_26(case2_data[26]),
        .data_out_27(case2_data[27]),
        .data_out_28(case2_data[28]),
        .data_out_29(case2_data[29]),
        .data_out_30(case2_data[30]),
        .data_out_31(case2_data[31])
    );

    (* keep_hierarchy = "yes", dont_touch = "yes", keep = "yes" *)
    case3_shift u_case3 (
        .clock(core_clock), .reset(core_reset),
        .data_in_0(core_test_in[0]),
        .data_in_1(core_test_in[1]),
        .data_in_2(core_test_in[2]),
        .data_in_3(core_test_in[3]),
        .data_in_4(core_test_in[4]),
        .data_in_5(core_test_in[5]),
        .data_in_6(core_test_in[6]),
        .data_in_7(core_test_in[7]),
        .data_out_0(case3_data[0]),
        .data_out_1(case3_data[1]),
        .data_out_2(case3_data[2]),
        .data_out_3(case3_data[3]),
        .data_out_4(case3_data[4]),
        .data_out_5(case3_data[5]),
        .data_out_6(case3_data[6]),
        .data_out_7(case3_data[7]),
        .data_out_8(case3_data[8]),
        .data_out_9(case3_data[9]),
        .data_out_10(case3_data[10]),
        .data_out_11(case3_data[11]),
        .data_out_12(case3_data[12]),
        .data_out_13(case3_data[13]),
        .data_out_14(case3_data[14]),
        .data_out_15(case3_data[15]),
        .data_out_16(case3_data[16]),
        .data_out_17(case3_data[17]),
        .data_out_18(case3_data[18]),
        .data_out_19(case3_data[19]),
        .data_out_20(case3_data[20]),
        .data_out_21(case3_data[21]),
        .data_out_22(case3_data[22]),
        .data_out_23(case3_data[23]),
        .data_out_24(case3_data[24]),
        .data_out_25(case3_data[25]),
        .data_out_26(case3_data[26]),
        .data_out_27(case3_data[27]),
        .data_out_28(case3_data[28]),
        .data_out_29(case3_data[29]),
        .data_out_30(case3_data[30]),
        .data_out_31(case3_data[31])
    );

    // Observe all 32 output bits of case1; no data path enters another core.
    assign case1_observe[0] = ^{case1_data[0], case1_data[4], case1_data[8], case1_data[12], case1_data[16], case1_data[20], case1_data[24], case1_data[28]};
    assign case1_observe[1] = ^{case1_data[1], case1_data[5], case1_data[9], case1_data[13], case1_data[17], case1_data[21], case1_data[25], case1_data[29]};
    assign case1_observe[2] = ^{case1_data[2], case1_data[6], case1_data[10], case1_data[14], case1_data[18], case1_data[22], case1_data[26], case1_data[30]};
    assign case1_observe[3] = ^{case1_data[3], case1_data[7], case1_data[11], case1_data[15], case1_data[19], case1_data[23], case1_data[27], case1_data[31]};

    // Observe all 32 output bits of case2; no data path enters another core.
    assign case2_observe[0] = ^{case2_data[0], case2_data[3], case2_data[6], case2_data[9], case2_data[12], case2_data[15], case2_data[18], case2_data[21], case2_data[24], case2_data[27], case2_data[30]};
    assign case2_observe[1] = ^{case2_data[1], case2_data[4], case2_data[7], case2_data[10], case2_data[13], case2_data[16], case2_data[19], case2_data[22], case2_data[25], case2_data[28], case2_data[31]};
    assign case2_observe[2] = ^{case2_data[2], case2_data[5], case2_data[8], case2_data[11], case2_data[14], case2_data[17], case2_data[20], case2_data[23], case2_data[26], case2_data[29]};

    // Observe all 32 output bits of case3; no data path enters another core.
    assign case3_observe[0] = ^{case3_data[0], case3_data[3], case3_data[6], case3_data[9], case3_data[12], case3_data[15], case3_data[18], case3_data[21], case3_data[24], case3_data[27], case3_data[30]};
    assign case3_observe[1] = ^{case3_data[1], case3_data[4], case3_data[7], case3_data[10], case3_data[13], case3_data[16], case3_data[19], case3_data[22], case3_data[25], case3_data[28], case3_data[31]};
    assign case3_observe[2] = ^{case3_data[2], case3_data[5], case3_data[8], case3_data[11], case3_data[14], case3_data[17], case3_data[20], case3_data[23], case3_data[26], case3_data[29]};

    // Output partition: case1 [3:0], case2 [6:4], case3 [9:7].
    always @(posedge core_clock) begin
        if (core_reset)
            core_test_out <= 10'b0;
        else
            core_test_out <= {case3_observe, case2_observe, case1_observe};
    end
endmodule

`default_nettype wire
